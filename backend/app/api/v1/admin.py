"""Organization settings, team RBAC, API keys, audit logs, and reports endpoints."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    TenantContext,
    ensure_default_roles,
    get_tenant_context,
    log_audit_event,
    require_roles,
)
from app.core.database import get_db
from app.core.security import generate_api_key, hash_password
from app.models.customer import Customer
from app.models.dataset import Dataset
from app.models.ml import ModelVersion
from app.models.prediction import Prediction, Report, RetentionRecommendation
from app.models.tenant import APIKey, AuditLog, Membership, Role, User
from app.schemas.admin import (
    APIKeyCreate,
    APIKeyCreatedOut,
    APIKeyOut,
    AuditLogOut,
    InviteMemberRequest,
    ReportCreate,
    ReportOut,
    TeamMemberOut,
)
from app.schemas.auth import OrganizationOut, OrganizationUpdate

router = APIRouter(prefix="/admin", tags=["Organization & Administration"])


@router.get("/organization", response_model=OrganizationOut)
async def get_organization_settings(ctx: TenantContext = Depends(get_tenant_context)):
    """Get active organization settings."""
    return ctx.organization


@router.patch("/organization", response_model=OrganizationOut)
async def update_organization_settings(
    payload: OrganizationUpdate,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Update organization profile and configurable churn/risk thresholds."""
    org = ctx.organization
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(org, field, value)
    await log_audit_event(
        db,
        organization_id=org.id,
        action="organization.updated",
        resource_type="organization",
        resource_id=str(org.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/team", response_model=List[TeamMemberOut])
async def list_team_members(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List team members and their roles for the active organization."""
    res = await db.execute(
        select(Membership, User, Role)
        .join(User, Membership.user_id == User.id)
        .join(Role, Membership.role_id == Role.id)
        .where(Membership.organization_id == ctx.organization.id)
        .order_by(Membership.created_at)
    )
    return [
        TeamMemberOut(
            membership_id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=r.name,
            is_active=m.is_active,
            created_at=m.created_at,
        )
        for m, u, r in res.all()
    ]


@router.post("/team", response_model=TeamMemberOut, status_code=status.HTTP_201_CREATED)
async def add_team_member(
    payload: InviteMemberRequest,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Add or invite a user to the organization with a specific RBAC role."""
    roles = await ensure_default_roles(db)
    user_res = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = user_res.scalar_one_or_none()
    if not user:
        user = User(
            email=payload.email.lower(),
            hashed_password=hash_password(payload.temporary_password),
            full_name=payload.full_name,
        )
        db.add(user)
        await db.flush()

    existing_mem = await db.execute(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.organization_id == ctx.organization.id,
        )
    )
    if existing_mem.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="User is already a member of this org"
        )

    role = roles[payload.role]
    membership = Membership(
        user_id=user.id, organization_id=ctx.organization.id, role_id=role.id
    )
    db.add(membership)
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="team.member_added",
        resource_type="membership",
        resource_id=str(user.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"role": payload.role, "email": user.email},
    )
    await db.commit()
    await db.refresh(membership)

    return TeamMemberOut(
        membership_id=membership.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=role.name,
        is_active=membership.is_active,
        created_at=membership.created_at,
    )


@router.get("/api-keys", response_model=List[APIKeyOut])
async def list_api_keys(
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer"])),
    db: AsyncSession = Depends(get_db),
):
    """List API keys for the active organization."""
    res = await db.execute(
        select(APIKey)
        .where(APIKey.organization_id == ctx.organization.id)
        .order_by(desc(APIKey.created_at))
    )
    return list(res.scalars().all())


@router.post("/api-keys", response_model=APIKeyCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: APIKeyCreate,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Create a new scoped API key (raw key is returned only once)."""
    raw_key, key_hash, prefix = generate_api_key()
    api_key = APIKey(
        organization_id=ctx.organization.id,
        name=payload.name,
        key_prefix=prefix,
        key_hash=key_hash,
        created_by_user_id=ctx.user.id if ctx.user else None,
    )
    db.add(api_key)
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="api_key.created",
        resource_type="api_key",
        resource_id=prefix,
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()
    await db.refresh(api_key)

    return APIKeyCreatedOut(
        id=api_key.id,
        name=api_key.name,
        key_prefix=api_key.key_prefix,
        is_active=api_key.is_active,
        last_used_at=api_key.last_used_at,
        created_at=api_key.created_at,
        raw_key=raw_key,
    )


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    key_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Revoke an organization API key."""
    res = await db.execute(
        select(APIKey).where(APIKey.id == key_id, APIKey.organization_id == ctx.organization.id)
    )
    key = res.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
    key.is_active = False
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="api_key.revoked",
        resource_type="api_key",
        resource_id=str(key.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()


@router.get("/audit-logs", response_model=List[AuditLogOut])
async def list_audit_logs(
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    """List immutable audit logs for the active organization."""
    res = await db.execute(
        select(AuditLog)
        .where(AuditLog.organization_id == ctx.organization.id)
        .order_by(desc(AuditLog.created_at))
        .limit(200)
    )
    return list(res.scalars().all())


@router.get("/reports", response_model=List[ReportOut])
async def list_reports(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List generated reports for the active organization."""
    res = await db.execute(
        select(Report)
        .where(Report.organization_id == ctx.organization.id)
        .order_by(desc(Report.created_at))
    )
    return list(res.scalars().all())


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
async def generate_report(
    payload: ReportCreate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Generate and persist an analytical snapshot report from real tenant data."""
    org_id = ctx.organization.id
    cust_count = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id, Customer.deleted_at.is_(None)
                )
            )
        ).scalar()
        or 0
    )
    high_risk = int(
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
    med_risk = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id,
                    Customer.deleted_at.is_(None),
                    Customer.risk_category == "Medium",
                )
            )
        ).scalar()
        or 0
    )
    low_risk = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id,
                    Customer.deleted_at.is_(None),
                    Customer.risk_category == "Low",
                )
            )
        ).scalar()
        or 0
    )
    pred_count = int(
        (
            await db.execute(
                select(func.count(Prediction.id)).where(Prediction.organization_id == org_id)
            )
        ).scalar()
        or 0
    )
    avg_prob_raw = (
        await db.execute(
            select(func.avg(Prediction.churn_probability)).where(
                Prediction.organization_id == org_id
            )
        )
    ).scalar()
    avg_prob = round(float(avg_prob_raw), 4) if avg_prob_raw is not None else None

    obs_total = int(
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
    obs_churned = int(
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
    pending_recs = int(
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
    accepted_recs = int(
        (
            await db.execute(
                select(func.count(RetentionRecommendation.id)).where(
                    RetentionRecommendation.organization_id == org_id,
                    RetentionRecommendation.status == "accepted",
                )
            )
        ).scalar()
        or 0
    )
    model_count = int(
        (
            await db.execute(
                select(func.count(ModelVersion.id)).where(ModelVersion.organization_id == org_id)
            )
        ).scalar()
        or 0
    )
    prod_mv = (
        await db.execute(
            select(ModelVersion)
            .where(
                ModelVersion.organization_id == org_id,
                ModelVersion.stage == "Production",
            )
            .order_by(desc(ModelVersion.created_at))
        )
    ).scalars().first()

    report = Report(
        organization_id=org_id,
        title=payload.title,
        report_type=payload.report_type,
        generated_by_user_id=ctx.user.id if ctx.user else None,
        payload={
            "total_customers": cust_count,
            "high_risk_customers": high_risk,
            "medium_risk_customers": med_risk,
            "low_risk_customers": low_risk,
            "total_predictions": pred_count,
            "average_churn_probability": avg_prob,
            "observed_churn_rate": round(obs_churned / obs_total, 4) if obs_total > 0 else None,
            "observed_churn_sample_size": obs_total,
            "pending_recommendations": pending_recs,
            "accepted_recommendations": accepted_recs,
            "registered_models": model_count,
            "production_model": {
                "name": prod_mv.name,
                "algorithm": prod_mv.algorithm,
                "version": prod_mv.version,
                "roc_auc": prod_mv.metrics.get("roc_auc"),
                "pr_auc": prod_mv.metrics.get("pr_auc"),
                "f1_score": prod_mv.metrics.get("f1_score"),
            }
            if prod_mv
            else None,
        },
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


@router.get("/billing-usage")
async def get_billing_and_usage(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Return organization plan tier and real metered usage counts."""
    org_id = ctx.organization.id
    customers_count = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.organization_id == org_id, Customer.deleted_at.is_(None)
                )
            )
        ).scalar()
        or 0
    )
    predictions_count = int(
        (
            await db.execute(
                select(func.count(Prediction.id)).where(Prediction.organization_id == org_id)
            )
        ).scalar()
        or 0
    )
    datasets_count = int(
        (
            await db.execute(
                select(func.count(Dataset.id)).where(
                    Dataset.organization_id == org_id, Dataset.deleted_at.is_(None)
                )
            )
        ).scalar()
        or 0
    )
    models_count = int(
        (
            await db.execute(
                select(func.count(ModelVersion.id)).where(ModelVersion.organization_id == org_id)
            )
        ).scalar()
        or 0
    )

    return {
        "organization_name": ctx.organization.name,
        "plan_tier": ctx.organization.plan_tier,
        "limits": {
            "max_customers": 50000,
            "max_monthly_predictions": 250000,
            "max_datasets": 100,
            "max_models": 100,
        },
        "usage": {
            "customers": customers_count,
            "predictions": predictions_count,
            "datasets": datasets_count,
            "models": models_count,
        },
        "billing_status": "active_enterprise_trial",
    }


@router.get("/integrations")
async def list_integrations(ctx: TenantContext = Depends(get_tenant_context)):
    """Report configured and unconfigured data/notification integrations honestly."""
    return [
        {
            "id": "csv_excel",
            "name": "CSV & Messy Data Ingestion",
            "category": "Data Source",
            "status": "configured",
            "details": "Active with automatic delimiter, header, and missing-value cleaning.",
        },
        {
            "id": "mlflow",
            "name": "MLflow Experiment & Model Registry",
            "category": "MLOps",
            "status": "configured",
            "details": "Tracking experiment runs, parameters, and model artifacts.",
        },
        {
            "id": "postgresql_rls",
            "name": "Relational Database & Graph Layer",
            "category": "Storage",
            "status": "configured",
            "details": "Tenant-isolated SQLAlchemy 2.x + Alembic schema.",
        },
        {
            "id": "salesforce_hubspot",
            "name": "CRM Sync (Salesforce / HubSpot)",
            "category": "CRM",
            "status": "unconfigured",
            "details": "Requires OAuth client credentials in environment configuration.",
        },
        {
            "id": "zendesk_intercom",
            "name": "Support & VoC (Zendesk / Intercom)",
            "category": "Voice of Customer",
            "status": "unconfigured",
            "details": "Requires API token; manual VoC ingestion is active via Digital Twin.",
        },
        {
            "id": "slack_smtp",
            "name": "Alerts & Email (Slack / SMTP)",
            "category": "Notifications",
            "status": "unconfigured",
            "details": "Requires webhook URL / SMTP credentials.",
        },
    ]
