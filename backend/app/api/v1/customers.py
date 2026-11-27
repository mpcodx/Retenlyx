"""Customer CRUD, filtering, sorting, search, notes, and prediction history endpoints."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context, log_audit_event, require_roles
from app.core.database import get_db
from app.models.customer import Customer
from app.models.prediction import Prediction
from app.schemas.customer import (
    CustomerCreate,
    CustomerNoteCreate,
    CustomerOut,
    CustomerUpdate,
    PaginatedCustomers,
)
from app.schemas.prediction import PredictionOut

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=PaginatedCustomers)
async def list_customers(
    search: Optional[str] = Query(default=None),
    risk_category: Optional[str] = Query(default=None),
    retention_status: Optional[str] = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List customers for the authenticated organization with filtering, search, and sorting."""
    filters = [
        Customer.organization_id == ctx.organization.id,
        Customer.deleted_at.is_(None),
    ]
    if search:
        pattern = f"%{search}%"
        filters.append(
            or_(
                Customer.external_customer_id.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.email.ilike(pattern),
            )
        )
    if risk_category:
        filters.append(Customer.risk_category == risk_category)
    if retention_status:
        filters.append(Customer.retention_status == retention_status)

    total_res = await db.execute(select(func.count(Customer.id)).where(*filters))
    total = int(total_res.scalar() or 0)

    allowed_sort = {
        "created_at": Customer.created_at,
        "latest_churn_probability": Customer.latest_churn_probability,
        "monthly_charges": Customer.monthly_charges,
        "tenure": Customer.tenure,
        "risk_score": Customer.risk_score,
    }
    sort_col = allowed_sort.get(sort_by, Customer.created_at)
    order_fn = desc(sort_col) if sort_order == "desc" else asc(sort_col)

    stmt = (
        select(Customer)
        .where(*filters)
        .order_by(order_fn)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    res = await db.execute(stmt)
    items = list(res.scalars().all())
    return PaginatedCustomers(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Create a new customer scoped to the active organization."""
    existing = await db.execute(
        select(Customer).where(
            Customer.organization_id == ctx.organization.id,
            Customer.external_customer_id == payload.external_customer_id,
            Customer.deleted_at.is_(None),
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Customer with this external_customer_id already exists in organization",
        )

    customer = Customer(organization_id=ctx.organization.id, **payload.model_dump())
    db.add(customer)
    await db.flush()
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="customer.created",
        resource_type="customer",
        resource_id=str(customer.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()
    await db.refresh(customer)
    return customer


@router.get("/{customer_id}", response_model=CustomerOut)
async def get_customer(
    customer_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Get a single customer by ID within the active organization."""
    res = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.organization_id == ctx.organization.id,
            Customer.deleted_at.is_(None),
        )
    )
    customer = res.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    return customer


@router.patch("/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Update customer attributes or retention status."""
    res = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.organization_id == ctx.organization.id,
            Customer.deleted_at.is_(None),
        )
    )
    customer = res.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)

    await db.commit()
    await db.refresh(customer)
    return customer


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(
    customer_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete a customer within the active organization."""
    res = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.organization_id == ctx.organization.id,
            Customer.deleted_at.is_(None),
        )
    )
    customer = res.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    customer.deleted_at = datetime.now(timezone.utc)
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="customer.deleted",
        resource_type="customer",
        resource_id=str(customer.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()


@router.post("/{customer_id}/notes", response_model=CustomerOut)
async def add_customer_note(
    customer_id: uuid.UUID,
    payload: CustomerNoteCreate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Append a retention note to a customer profile."""
    res = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.organization_id == ctx.organization.id,
            Customer.deleted_at.is_(None),
        )
    )
    customer = res.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    notes = list(customer.notes or [])
    notes.append(
        {
            "author": ctx.user.email if ctx.user else "api_key",
            "note": payload.note,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    customer.notes = notes
    await db.commit()
    await db.refresh(customer)
    return customer


@router.get("/{customer_id}/predictions", response_model=list[PredictionOut])
async def get_customer_predictions(
    customer_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Return prediction history for a specific customer."""
    res = await db.execute(
        select(Prediction)
        .where(
            Prediction.customer_id == customer_id,
            Prediction.organization_id == ctx.organization.id,
        )
        .order_by(desc(Prediction.created_at))
        .limit(50)
    )
    return list(res.scalars().all())
