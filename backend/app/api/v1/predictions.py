"""Single, bulk CSV, history, and sanitized CSV export prediction endpoints."""

import csv
import io
import uuid
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import TenantContext, get_tenant_context, log_audit_event, require_roles
from app.core.database import get_db
from app.core.security import sanitize_csv_cell
from app.ml.prediction.predictor import predict_batch, predict_single
from app.ml.registry.artifact_store import LocalArtifactStore
from app.models.customer import Customer
from app.models.ml import ModelVersion
from app.models.prediction import Prediction, PredictionExplanation, RetentionRecommendation
from app.schemas.prediction import PredictionOut, SinglePredictionRequest
from app.services.retention import generate_retention_recommendations

router = APIRouter(prefix="/predictions", tags=["Predictions"])


async def _resolve_model_for_org(
    db: AsyncSession, organization_id: uuid.UUID, model_version_id: Optional[uuid.UUID] = None
) -> ModelVersion:
    if model_version_id:
        res = await db.execute(
            select(ModelVersion).where(
                ModelVersion.id == model_version_id,
                ModelVersion.organization_id == organization_id,
            )
        )
        mv = res.scalar_one_or_none()
        if not mv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
        return mv

    # Prefer Production model, fallback to Approved, then Candidate
    for stage in ("Production", "Approved", "Candidate"):
        res = await db.execute(
            select(ModelVersion)
            .where(ModelVersion.organization_id == organization_id, ModelVersion.stage == stage)
            .order_by(desc(ModelVersion.created_at))
        )
        mv = res.scalars().first()
        if mv:
            return mv

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="No trained model available for this organization. Train a model first.",
    )


def _customer_to_feature_dict(c: Customer) -> Dict[str, Any]:
    return {
        "customerID": c.external_customer_id,
        "gender": c.gender,
        "SeniorCitizen": c.senior_citizen,
        "Partner": c.partner,
        "Dependents": c.dependents,
        "tenure": c.tenure,
        "PhoneService": c.phone_service,
        "MultipleLines": c.multiple_lines,
        "InternetService": c.internet_service,
        "OnlineSecurity": c.online_security,
        "OnlineBackup": c.online_backup,
        "DeviceProtection": c.device_protection,
        "TechSupport": c.tech_support,
        "StreamingTV": c.streaming_tv,
        "StreamingMovies": c.streaming_movies,
        "Contract": c.contract,
        "PaperlessBilling": c.paperless_billing,
        "PaymentMethod": c.payment_method,
        "MonthlyCharges": c.monthly_charges,
        "TotalCharges": c.total_charges,
        "support_tickets_count": c.support_tickets_count,
        "payment_delays_count": c.payment_delays_count,
    }


@router.post("", response_model=PredictionOut, status_code=status.HTTP_201_CREATED)
async def create_prediction(
    payload: SinglePredictionRequest,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Run single customer churn prediction with SHAP explanation and retention recommendations."""
    mv = await _resolve_model_for_org(db, ctx.organization.id, payload.model_version_id)
    store = LocalArtifactStore()
    bundle = store.load_bundle(mv.artifact_path)

    customer: Optional[Customer] = None
    features = dict(payload.features)
    if payload.customer_id:
        c_res = await db.execute(
            select(Customer).where(
                Customer.id == payload.customer_id,
                Customer.organization_id == ctx.organization.id,
                Customer.deleted_at.is_(None),
            )
        )
        customer = c_res.scalar_one_or_none()
        if not customer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
        merged = _customer_to_feature_dict(customer)
        merged.update(features)
        features = merged

    result = predict_single(
        bundle=bundle,
        customer_data=features,
        threshold=payload.threshold or ctx.organization.default_churn_threshold,
        high_threshold=ctx.organization.high_risk_threshold,
        medium_threshold=ctx.organization.medium_risk_threshold,
        include_explanation=True,
    )

    pred = Prediction(
        organization_id=ctx.organization.id,
        customer_id=customer.id if customer else None,
        model_version_id=mv.id,
        external_customer_id=features.get("customerID") or features.get("external_customer_id"),
        churn_probability=result["churn_probability"],
        predicted_label=result["predicted_label"],
        threshold_used=result["threshold_used"],
        risk_category=result["risk_category"],
        health_score=result["health_score"],
        risk_score=result["risk_score"],
        input_features=features,
    )
    db.add(pred)
    await db.flush()

    if result["explanation"]:
        exp = result["explanation"]
        db.add(
            PredictionExplanation(
                organization_id=ctx.organization.id,
                prediction_id=pred.id,
                method=exp["method"],
                base_value=exp["base_value"],
                positive_contributors=exp["positive_contributors"],
                negative_contributors=exp["negative_contributors"],
                summary=exp["summary"],
            )
        )

    recs = generate_retention_recommendations(
        features, result["risk_category"], result["churn_probability"]
    )
    for rec in recs:
        db.add(
            RetentionRecommendation(
                organization_id=ctx.organization.id,
                customer_id=customer.id if customer else None,
                prediction_id=pred.id,
                **rec,
            )
        )

    if customer:
        customer.latest_churn_probability = result["churn_probability"]
        customer.risk_category = result["risk_category"]
        customer.health_score = result["health_score"]
        customer.risk_score = result["risk_score"]

    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="prediction.created",
        resource_type="prediction",
        resource_id=str(pred.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()

    res = await db.execute(
        select(Prediction)
        .options(selectinload(Prediction.explanation), selectinload(Prediction.recommendations))
        .where(Prediction.id == pred.id)
    )
    return res.scalar_one()


@router.post("/bulk", status_code=status.HTTP_201_CREATED)
async def bulk_predict_csv(
    request: Request,
    file: UploadFile = File(...),
    model_version_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Run bulk churn predictions on an uploaded CSV file."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CSV file required")

    content = await file.read()
    df = pd.read_csv(io.BytesIO(content))
    if df.empty:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded CSV is empty")

    mv = await _resolve_model_for_org(db, ctx.organization.id, model_version_id)
    store = LocalArtifactStore()
    bundle = store.load_bundle(mv.artifact_path)

    batch_id = str(uuid.uuid4())
    results = predict_batch(
        bundle=bundle,
        df=df,
        threshold=ctx.organization.default_churn_threshold,
        high_threshold=ctx.organization.high_risk_threshold,
        medium_threshold=ctx.organization.medium_risk_threshold,
    )

    for idx, row in enumerate(results):
        raw_row = df.iloc[idx].to_dict()
        clean_features = {
            str(k): (
                None
                if pd.isna(v)
                else (v.item() if hasattr(v, "item") else v)
            )
            for k, v in raw_row.items()
        }
        pred = Prediction(
            organization_id=ctx.organization.id,
            model_version_id=mv.id,
            external_customer_id=row["external_customer_id"],
            batch_id=batch_id,
            churn_probability=row["churn_probability"],
            predicted_label=row["predicted_label"],
            threshold_used=row["threshold_used"],
            risk_category=row["risk_category"],
            health_score=row["health_score"],
            risk_score=row["risk_score"],
            input_features=clean_features,
        )
        db.add(pred)
        if row["risk_category"] in ("High", "Medium"):
            await db.flush()
            for rec in generate_retention_recommendations(
                clean_features, row["risk_category"], row["churn_probability"]
            ):
                db.add(
                    RetentionRecommendation(
                        organization_id=ctx.organization.id,
                        prediction_id=pred.id,
                        **rec,
                    )
                )

    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="prediction.bulk_completed",
        resource_type="prediction_batch",
        resource_id=batch_id,
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"count": len(results)},
    )
    await db.commit()

    return {
        "batch_id": batch_id,
        "model_version_id": str(mv.id),
        "total_predictions": len(results),
        "high_risk_count": sum(1 for r in results if r["risk_category"] == "High"),
        "results": results[:100],
    }


@router.get("", response_model=List[PredictionOut])
async def list_predictions(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List recent predictions for the active organization."""
    res = await db.execute(
        select(Prediction)
        .options(selectinload(Prediction.explanation), selectinload(Prediction.recommendations))
        .where(Prediction.organization_id == ctx.organization.id)
        .order_by(desc(Prediction.created_at))
        .limit(limit)
    )
    return list(res.scalars().all())


@router.get("/export/csv")
async def export_predictions_csv(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Export tenant predictions as CSV with formula-injection protection."""
    res = await db.execute(
        select(Prediction)
        .where(Prediction.organization_id == ctx.organization.id)
        .order_by(desc(Prediction.created_at))
        .limit(1000)
    )
    preds = res.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "prediction_id",
            "external_customer_id",
            "churn_probability",
            "predicted_label",
            "risk_category",
            "health_score",
            "risk_score",
            "threshold_used",
            "created_at",
        ]
    )
    for p in preds:
        writer.writerow(
            [
                str(p.id),
                sanitize_csv_cell(p.external_customer_id or ""),
                p.churn_probability,
                p.predicted_label,
                sanitize_csv_cell(p.risk_category),
                p.health_score,
                p.risk_score,
                p.threshold_used,
                p.created_at.isoformat(),
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=churniq_predictions.csv"},
    )


@router.get("/{prediction_id}", response_model=PredictionOut)
async def get_prediction(
    prediction_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Get a single prediction with explanation and recommendations."""
    res = await db.execute(
        select(Prediction)
        .options(selectinload(Prediction.explanation), selectinload(Prediction.recommendations))
        .where(
            Prediction.id == prediction_id,
            Prediction.organization_id == ctx.organization.id,
        )
    )
    pred = res.scalar_one_or_none()
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction not found")
    return pred
