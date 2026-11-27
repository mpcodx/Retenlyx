"""ML training, experiment tracking, model registry, approval, and promotion endpoints."""

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context, log_audit_event, require_roles
from app.core.database import get_db
from app.ml.ingestion.loader import load_csv_dataset
from app.ml.training.trainer import train_and_compare_models
from app.ml.validation.validator import validate_churn_dataset
from app.models.dataset import DatasetVersion
from app.models.ml import ModelVersion, TrainingRun
from app.schemas.ml import ModelApproveRequest, ModelVersionOut, TrainingRunOut, TrainRequest

router = APIRouter(prefix="/ml", tags=["Machine Learning & Registry"])


@router.post("/train", response_model=TrainingRunOut, status_code=status.HTTP_201_CREATED)
async def train_models(
    payload: TrainRequest,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer"])),
    db: AsyncSession = Depends(get_db),
):
    """Train and compare ML models on a validated dataset version."""
    dv_res = await db.execute(
        select(DatasetVersion).where(
            DatasetVersion.id == payload.dataset_version_id,
            DatasetVersion.organization_id == ctx.organization.id,
        )
    )
    dataset_version = dv_res.scalar_one_or_none()
    if not dataset_version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset version not found")

    df, _ = load_csv_dataset(Path(dataset_version.file_path))
    # Persist cleaned version if raw file had messy/headerless formatting
    df.to_csv(dataset_version.file_path, index=False)
    val_report = validate_churn_dataset(df, require_target=False)
    if val_report["status"] == "failed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dataset failed validation for training: {val_report['errors']}",
        )

    run = TrainingRun(
        organization_id=ctx.organization.id,
        dataset_version_id=dataset_version.id,
        triggered_by_user_id=ctx.user.id if ctx.user else None,
        trigger_type=payload.trigger_type,
        status="running",
        random_seed=payload.random_seed,
        config={"algorithms": payload.algorithms, "cv_folds": payload.cv_folds},
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()

    try:
        result = train_and_compare_models(
            df=df,
            organization_id=str(ctx.organization.id),
            dataset_version_id=str(dataset_version.id),
            algorithms=payload.algorithms,
            random_seed=payload.random_seed,
            cv_folds=payload.cv_folds,
            custom_params=payload.hyperparameters,
        )
        run.status = "completed"
        run.mlflow_experiment_id = result.get("mlflow_experiment_id")
        run.completed_at = datetime.now(timezone.utc)
        run.comparison_summary = {
            "recommended_candidate": result["recommended_candidate"],
            "split_sizes": result["split_sizes"],
            "models": [
                {
                    "algorithm": m["algorithm"],
                    "roc_auc": m["metrics"]["roc_auc"],
                    "pr_auc": m["metrics"]["pr_auc"],
                    "f1_score": m["metrics"]["f1_score"],
                    "composite_score": m["metrics"]["composite_score"],
                    "optimal_threshold": m["optimal_threshold"],
                }
                for m in result["models"]
            ],
        }

        for idx, m in enumerate(result["models"]):
            # Top-ranked model enters 'Candidate' stage; others enter 'Development'
            stage = "Candidate" if idx == 0 else "Development"
            mv = ModelVersion(
                organization_id=ctx.organization.id,
                training_run_id=run.id,
                dataset_version_id=dataset_version.id,
                name=f"churn-{m['algorithm']}",
                algorithm=m["algorithm"],
                version=f"v{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{idx + 1}",
                stage=stage,
                approval_status="pending",
                artifact_path=m["artifact_path"],
                mlflow_model_uri=f"runs:/{m['mlflow_run_id']}/model" if m["mlflow_run_id"] else None,
                optimal_threshold=m["optimal_threshold"],
                hyperparameters=m["hyperparameters"],
                metrics=m["metrics"],
                feature_importance=m["feature_importance"],
                baseline_stats=m["baseline_stats"],
            )
            db.add(mv)

        await log_audit_event(
            db,
            organization_id=ctx.organization.id,
            action="ml.training_completed",
            resource_type="training_run",
            resource_id=str(run.id),
            actor_user_id=ctx.user.id if ctx.user else None,
            request=request,
            details={"recommended_candidate": result["recommended_candidate"]},
        )
        await db.commit()
        await db.refresh(run)
        return run

    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.completed_at = datetime.now(timezone.utc)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Training failed: {exc}",
        )


@router.get("/experiments", response_model=List[TrainingRunOut])
async def list_experiments(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List training runs / ML experiments for the active organization."""
    res = await db.execute(
        select(TrainingRun)
        .where(TrainingRun.organization_id == ctx.organization.id)
        .order_by(desc(TrainingRun.created_at))
    )
    return list(res.scalars().all())


@router.get("/models", response_model=List[ModelVersionOut])
async def list_models(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List all registered model versions for the active organization."""
    res = await db.execute(
        select(ModelVersion)
        .where(ModelVersion.organization_id == ctx.organization.id)
        .order_by(desc(ModelVersion.created_at))
    )
    return list(res.scalars().all())


@router.get("/models/{model_id}", response_model=ModelVersionOut)
async def get_model(
    model_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Get details of a single registered model version."""
    res = await db.execute(
        select(ModelVersion).where(
            ModelVersion.id == model_id,
            ModelVersion.organization_id == ctx.organization.id,
        )
    )
    model = res.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found")
    return model


@router.post("/models/{model_id}/approve", response_model=ModelVersionOut)
async def approve_model(
    model_id: uuid.UUID,
    payload: ModelApproveRequest,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer"])),
    db: AsyncSession = Depends(get_db),
):
    """Approve or reject a model version before production promotion."""
    res = await db.execute(
        select(ModelVersion).where(
            ModelVersion.id == model_id,
            ModelVersion.organization_id == ctx.organization.id,
        )
    )
    model = res.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found")

    if payload.approved:
        # Basic evaluation gate: require ROC-AUC >= 0.55
        roc_auc = float(model.metrics.get("roc_auc", 0.0))
        if roc_auc < 0.55:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Model fails minimum evaluation gate (roc_auc={roc_auc} < 0.55)",
            )
        model.approval_status = "approved"
        model.stage = "Approved"
        model.approved_by_user_id = ctx.user.id if ctx.user else None
        model.approved_at = datetime.now(timezone.utc)
    else:
        model.approval_status = "rejected"
        model.stage = "Archived"

    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="ml.model_approved" if payload.approved else "ml.model_rejected",
        resource_type="model_version",
        resource_id=str(model.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"notes": payload.notes},
    )
    await db.commit()
    await db.refresh(model)
    return model


@router.post("/models/{model_id}/rollback", response_model=ModelVersionOut)
async def rollback_to_model(
    model_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Roll back Production to a previously approved/archived model version."""
    res = await db.execute(
        select(ModelVersion).where(
            ModelVersion.id == model_id,
            ModelVersion.organization_id == ctx.organization.id,
        )
    )
    target = res.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found")
    if target.approval_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only roll back to a previously approved model version",
        )

    await db.execute(
        update(ModelVersion)
        .where(
            ModelVersion.organization_id == ctx.organization.id,
            ModelVersion.stage == "Production",
            ModelVersion.id != target.id,
        )
        .values(stage="Archived")
    )
    target.stage = "Production"

    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="ml.model_rollback",
        resource_type="model_version",
        resource_id=str(target.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"version": target.version, "algorithm": target.algorithm},
    )
    await db.commit()
    await db.refresh(target)
    return target


@router.post("/models/{model_id}/promote", response_model=ModelVersionOut)
async def promote_model(
    model_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Promote an approved model version to Production, archiving any previous Production model."""
    res = await db.execute(
        select(ModelVersion).where(
            ModelVersion.id == model_id,
            ModelVersion.organization_id == ctx.organization.id,
        )
    )
    model = res.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found")

    if model.approval_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Model must be approved before promotion to Production",
        )

    # Archive existing Production model(s) for this tenant
    await db.execute(
        update(ModelVersion)
        .where(
            ModelVersion.organization_id == ctx.organization.id,
            ModelVersion.stage == "Production",
            ModelVersion.id != model.id,
        )
        .values(stage="Archived")
    )
    model.stage = "Production"

    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="ml.model_promoted",
        resource_type="model_version",
        resource_id=str(model.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"version": model.version, "algorithm": model.algorithm},
    )
    await db.commit()
    await db.refresh(model)
    return model


@router.post("/models/{model_id}/rollback", response_model=ModelVersionOut)
async def rollback_to_model(
    model_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Roll back Production to a previously approved/archived model version."""
    res = await db.execute(
        select(ModelVersion).where(
            ModelVersion.id == model_id,
            ModelVersion.organization_id == ctx.organization.id,
        )
    )
    target = res.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found")
    if target.approval_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only roll back to a previously approved model version",
        )

    await db.execute(
        update(ModelVersion)
        .where(
            ModelVersion.organization_id == ctx.organization.id,
            ModelVersion.stage == "Production",
            ModelVersion.id != target.id,
        )
        .values(stage="Archived")
    )
    target.stage = "Production"

    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="ml.model_rollback",
        resource_type="model_version",
        resource_id=str(target.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"version": target.version, "algorithm": target.algorithm},
    )
    await db.commit()
    await db.refresh(target)
    return target
