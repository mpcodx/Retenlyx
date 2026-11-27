"""Model health, data drift, and live performance monitoring endpoints."""

import pandas as pd
from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context
from app.core.database import get_db
from app.ml.evaluation.metrics import evaluate_binary_classifier
from app.ml.monitoring.drift import detect_data_drift
from app.models.customer import Customer
from app.models.ml import ModelVersion, TrainingRun
from app.models.prediction import Prediction

router = APIRouter(prefix="/monitoring", tags=["Monitoring & MLOps"])


async def _get_active_model(db: AsyncSession, org_id) -> ModelVersion | None:
    for stage in ("Production", "Approved", "Candidate"):
        res = await db.execute(
            select(ModelVersion)
            .where(ModelVersion.organization_id == org_id, ModelVersion.stage == stage)
            .order_by(desc(ModelVersion.created_at))
        )
        mv = res.scalars().first()
        if mv:
            return mv
    return None


@router.get("/model-health")
async def get_model_health(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Report active model status, training run health, and prediction volume."""
    mv = await _get_active_model(db, ctx.organization.id)
    runs_res = await db.execute(
        select(TrainingRun)
        .where(TrainingRun.organization_id == ctx.organization.id)
        .order_by(desc(TrainingRun.created_at))
        .limit(10)
    )
    runs = runs_res.scalars().all()
    failed_runs = sum(1 for r in runs if r.status == "failed")

    preds_res = await db.execute(
        select(Prediction.churn_probability)
        .where(Prediction.organization_id == ctx.organization.id)
        .order_by(desc(Prediction.created_at))
        .limit(500)
    )
    probs = [float(p) for p in preds_res.scalars().all()]

    return {
        "active_model": {
            "id": str(mv.id),
            "name": mv.name,
            "algorithm": mv.algorithm,
            "version": mv.version,
            "stage": mv.stage,
            "metrics": mv.metrics,
        }
        if mv
        else None,
        "recent_training_runs": len(runs),
        "failed_training_runs": failed_runs,
        "recent_predictions_count": len(probs),
        "mean_predicted_probability": round(sum(probs) / len(probs), 4) if probs else None,
        "status": "healthy" if mv and failed_runs == 0 else ("warning" if mv else "no_model"),
    }


@router.get("/data-drift")
async def get_data_drift(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Compute feature drift between training baseline and recent prediction inputs."""
    mv = await _get_active_model(db, ctx.organization.id)
    if not mv or not mv.baseline_stats:
        return {"status": "no_baseline", "drifted_features": [], "retraining_recommended": False}

    preds_res = await db.execute(
        select(Prediction.input_features)
        .where(Prediction.organization_id == ctx.organization.id)
        .order_by(desc(Prediction.created_at))
        .limit(500)
    )
    rows = [r for r in preds_res.scalars().all() if isinstance(r, dict) and r]
    if len(rows) < 5:
        return {
            "status": "insufficient_data",
            "sample_size": len(rows),
            "drifted_features": [],
            "retraining_recommended": False,
        }

    current_df = pd.DataFrame(rows)
    return detect_data_drift(mv.baseline_stats, current_df)


@router.get("/performance")
async def get_observed_performance(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Evaluate model performance strictly against observed ground-truth churn labels."""
    res = await db.execute(
        select(Customer)
        .where(
            Customer.organization_id == ctx.organization.id,
            Customer.deleted_at.is_(None),
            Customer.observed_churn.is_not(None),
            Customer.latest_churn_probability.is_not(None),
        )
        .limit(2000)
    )
    customers = res.scalars().all()
    if len(customers) < 5:
        return {
            "status": "insufficient_ground_truth",
            "labeled_count": len(customers),
            "metrics": None,
        }

    import numpy as np

    y_true = np.array([1 if c.observed_churn else 0 for c in customers])
    y_prob = np.array([float(c.latest_churn_probability) for c in customers])
    metrics = evaluate_binary_classifier(
        y_true, y_prob, threshold=ctx.organization.default_churn_threshold
    )
    return {
        "status": "evaluated",
        "labeled_count": len(customers),
        "metrics": metrics,
    }
