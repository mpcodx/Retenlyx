"""Analytics and reporting endpoints computed strictly from real tenant records."""

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context
from app.core.database import get_db
from app.models.customer import Customer
from app.models.ml import ModelVersion
from app.models.prediction import Prediction, RetentionRecommendation

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
async def get_analytics_overview(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Return real calculated KPIs distinguishing observed churn from predicted risk."""
    org_id = ctx.organization.id

    total_customers = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id, Customer.deleted_at.is_(None)
                )
            )
        ).scalar()
        or 0
    )

    high_risk_customers = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id,
                    Customer.deleted_at.is_(None),
                    Customer.risk_category == "High",
                )
            )
        ).scalar()
        or 0
    )

    observed_total = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id,
                    Customer.deleted_at.is_(None),
                    Customer.observed_churn.is_not(None),
                )
            )
        ).scalar()
        or 0
    )
    observed_churned = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id,
                    Customer.deleted_at.is_(None),
                    Customer.observed_churn.is_(True),
                )
            )
        ).scalar()
        or 0
    )
    observed_churn_rate = (
        round(observed_churned / observed_total, 4) if observed_total > 0 else None
    )

    avg_prob_raw = (
        await db.execute(
            select(func.avg(Prediction.churn_probability)).where(
                Prediction.organization_id == org_id
            )
        )
    ).scalar()
    avg_churn_probability = round(float(avg_prob_raw), 4) if avg_prob_raw is not None else None

    total_predictions = int(
        (
            await db.execute(
                select(func.count(Prediction.id)).where(Prediction.organization_id == org_id)
            )
        ).scalar()
        or 0
    )

    pending_recommendations = int(
        (
            await db.execute(
                select(func.count(RetentionRecommendation.id)).where(
                    RetentionRecommendation.organization_id == org_id,
                    RetentionRecommendation.status == "pending",
                )
            )
        ).scalar()
        or 0
    )

    return {
        "total_customers": total_customers,
        "predicted_high_risk_customers": high_risk_customers,
        "observed_churn_rate": observed_churn_rate,
        "observed_churn_sample_size": observed_total,
        "average_churn_probability": avg_churn_probability,
        "total_predictions": total_predictions,
        "pending_recommendations": pending_recommendations,
    }


@router.get("/churn-trends")
async def get_churn_trends(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Return predictions grouped by date with average predicted probability."""
    res = await db.execute(
        select(Prediction)
        .where(Prediction.organization_id == ctx.organization.id)
        .order_by(Prediction.created_at)
        .limit(1000)
    )
    preds = res.scalars().all()
    buckets: dict[str, dict] = {}
    for p in preds:
        day = p.created_at.strftime("%Y-%m-%d")
        if day not in buckets:
            buckets[day] = {"date": day, "predictions": 0, "high_risk": 0, "prob_sum": 0.0}
        buckets[day]["predictions"] += 1
        if p.risk_category == "High":
            buckets[day]["high_risk"] += 1
        buckets[day]["prob_sum"] += float(p.churn_probability)

    return [
        {
            "date": b["date"],
            "predictions": b["predictions"],
            "high_risk": b["high_risk"],
            "avg_probability": round(b["prob_sum"] / b["predictions"], 4),
        }
        for b in buckets.values()
    ]


@router.get("/risk-distribution")
async def get_risk_distribution(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Return customer count across Low, Medium, High, and Unscored risk tiers."""
    res = await db.execute(
        select(Customer.risk_category, func.count(Customer.id))
        .where(Customer.organization_id == ctx.organization.id, Customer.deleted_at.is_(None))
        .group_by(Customer.risk_category)
    )
    counts = {str(k or "Unscored"): int(v) for k, v in res.all()}
    return [
        {"risk_category": tier, "count": counts.get(tier, 0)}
        for tier in ("Low", "Medium", "High", "Unscored")
    ]


@router.get("/feature-importance")
async def get_feature_importance(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Return global feature importance from the active Production (or latest) model."""
    for stage in ("Production", "Approved", "Candidate", "Development"):
        res = await db.execute(
            select(ModelVersion)
            .where(
                ModelVersion.organization_id == ctx.organization.id,
                ModelVersion.stage == stage,
            )
            .order_by(desc(ModelVersion.created_at))
        )
        mv = res.scalars().first()
        if mv:
            items = [
                {"feature": k, "importance": v}
                for k, v in (mv.feature_importance or {}).items()
            ]
            return {
                "model_version_id": str(mv.id),
                "algorithm": mv.algorithm,
                "stage": mv.stage,
                "features": items,
            }
    return {"model_version_id": None, "algorithm": None, "stage": None, "features": []}
