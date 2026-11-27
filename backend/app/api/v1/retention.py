"""Retention recommendations and action logging endpoints."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context, require_roles
from app.core.database import get_db
from app.models.customer import Customer
from app.models.prediction import RetentionAction, RetentionRecommendation
from app.schemas.prediction import (
    RetentionActionCreate,
    RetentionRecommendationOut,
    RetentionRecommendationUpdate,
)

router = APIRouter(prefix="/retention", tags=["Retention"])


@router.get("/recommendations", response_model=List[RetentionRecommendationOut])
async def list_recommendations(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List retention recommendations for the active organization."""
    filters = [RetentionRecommendation.organization_id == ctx.organization.id]
    if status_filter:
        filters.append(RetentionRecommendation.status == status_filter)
    res = await db.execute(
        select(RetentionRecommendation)
        .where(*filters)
        .order_by(desc(RetentionRecommendation.created_at))
        .limit(100)
    )
    return list(res.scalars().all())


@router.patch("/recommendations/{rec_id}", response_model=RetentionRecommendationOut)
async def update_recommendation_status(
    rec_id: uuid.UUID,
    payload: RetentionRecommendationUpdate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Update status of a retention recommendation (accepted, dismissed, completed)."""
    res = await db.execute(
        select(RetentionRecommendation).where(
            RetentionRecommendation.id == rec_id,
            RetentionRecommendation.organization_id == ctx.organization.id,
        )
    )
    rec = res.scalar_one_or_none()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not found"
        )
    rec.status = payload.status
    await db.commit()
    await db.refresh(rec)
    return rec


@router.post("/actions", status_code=status.HTTP_201_CREATED)
async def log_retention_action(
    payload: RetentionActionCreate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Record an executed retention intervention for a customer."""
    c_res = await db.execute(
        select(Customer).where(
            Customer.id == payload.customer_id,
            Customer.organization_id == ctx.organization.id,
            Customer.deleted_at.is_(None),
        )
    )
    if not c_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    action = RetentionAction(
        organization_id=ctx.organization.id,
        customer_id=payload.customer_id,
        recommendation_id=payload.recommendation_id,
        performed_by_user_id=ctx.user.id if ctx.user else None,
        action_type=payload.action_type,
        notes=payload.notes,
        outcome=payload.outcome,
        executed_at=datetime.now(timezone.utc),
    )
    db.add(action)
    await db.commit()
    await db.refresh(action)
    return {
        "id": str(action.id),
        "customer_id": str(action.customer_id),
        "action_type": action.action_type,
        "outcome": action.outcome,
        "executed_at": action.executed_at,
    }
