"""Security Center APIs: security events, severity filtering, CSV export, sessions, saved views."""

import csv
import io
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context, require_roles
from app.core.database import get_db
from app.core.security import sanitize_csv_cell
from app.models.intelligence import AgentExecution
from app.models.security import SavedView, SecurityEvent, UserSession
from app.models.tenant import APIKey, AuditLog

router = APIRouter(prefix="/security", tags=["Security Center"])


class SavedViewCreate(BaseModel):
    view_type: str = Field(pattern="^(dashboard|customers)$")
    name: str = Field(min_length=2, max_length=120)
    config: Dict[str, Any] = Field(default_factory=dict)


@router.get("/overview")
async def get_security_overview(
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer"])),
    db: AsyncSession = Depends(get_db),
):
    org_id = ctx.organization.id
    active_sessions = int(
        (
            await db.execute(
                select(func.count(UserSession.id)).where(
                    UserSession.organization_id == org_id, UserSession.is_revoked.is_(False)
                )
            )
        ).scalar()
        or 0
    )
    failed_logins = int(
        (
            await db.execute(
                select(func.count(SecurityEvent.id)).where(
                    SecurityEvent.organization_id == org_id,
                    SecurityEvent.event_type == "auth.login_failed",
                )
            )
        ).scalar()
        or 0
    )
    high_sev_events = int(
        (
            await db.execute(
                select(func.count(SecurityEvent.id)).where(
                    SecurityEvent.organization_id == org_id,
                    SecurityEvent.severity.in_(["high", "critical"]),
                )
            )
        ).scalar()
        or 0
    )
    active_api_keys = int(
        (
            await db.execute(
                select(func.count(APIKey.id)).where(
                    APIKey.organization_id == org_id, APIKey.is_active.is_(True)
                )
            )
        ).scalar()
        or 0
    )
    agent_actions = int(
        (
            await db.execute(
                select(func.count(AgentExecution.id)).where(
                    AgentExecution.organization_id == org_id
                )
            )
        ).scalar()
        or 0
    )

    return {
        "active_sessions": active_sessions,
        "failed_login_attempts": failed_logins,
        "high_severity_events": high_sev_events,
        "active_api_keys": active_api_keys,
        "ai_agent_executions": agent_actions,
    }


@router.get("/events")
async def list_security_events(
    severity: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer"])),
    db: AsyncSession = Depends(get_db),
):
    filters = [SecurityEvent.organization_id == ctx.organization.id]
    if severity:
        filters.append(SecurityEvent.severity == severity)
    if event_type:
        filters.append(SecurityEvent.event_type == event_type)

    rows = (
        await db.execute(
            select(SecurityEvent)
            .where(*filters)
            .order_by(desc(SecurityEvent.created_at))
            .limit(limit)
        )
    ).scalars().all()

    return [
        {
            "id": str(r.id),
            "event_type": r.event_type,
            "severity": r.severity,
            "ip_address": r.ip_address,
            "summary": r.summary,
            "details": r.details,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/events/export")
async def export_security_events_csv(
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(SecurityEvent)
            .where(SecurityEvent.organization_id == ctx.organization.id)
            .order_by(desc(SecurityEvent.created_at))
            .limit(500)
        )
    ).scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "event_type", "severity", "ip_address", "summary", "created_at"])
    for r in rows:
        writer.writerow(
            [
                str(r.id),
                sanitize_csv_cell(r.event_type),
                sanitize_csv_cell(r.severity),
                sanitize_csv_cell(r.ip_address or ""),
                sanitize_csv_cell(r.summary),
                r.created_at.isoformat(),
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=churniq_security_events.csv"},
    )


@router.get("/sessions")
async def list_org_sessions(
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(UserSession)
            .where(UserSession.organization_id == ctx.organization.id)
            .order_by(desc(UserSession.last_active_at))
            .limit(50)
        )
    ).scalars().all()
    return [
        {
            "id": str(s.id),
            "user_id": str(s.user_id),
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "is_revoked": s.is_revoked,
            "last_active_at": s.last_active_at,
        }
        for s in rows
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: uuid.UUID,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    sess = (
        await db.execute(
            select(UserSession).where(
                UserSession.id == session_id,
                UserSession.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    sess.is_revoked = True
    await db.commit()


# --- Saved Dashboard & Table Views ---
@router.get("/saved-views")
async def list_saved_views(
    view_type: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    filters = [SavedView.organization_id == ctx.organization.id]
    if view_type:
        filters.append(SavedView.view_type == view_type)
    rows = (
        await db.execute(
            select(SavedView).where(*filters).order_by(desc(SavedView.created_at))
        )
    ).scalars().all()
    return [
        {"id": str(v.id), "view_type": v.view_type, "name": v.name, "config": v.config}
        for v in rows
    ]


@router.post("/saved-views", status_code=status.HTTP_201_CREATED)
async def create_saved_view(
    payload: SavedViewCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    if not ctx.user:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User context required")
    view = SavedView(
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        view_type=payload.view_type,
        name=payload.name,
        config=payload.config,
    )
    db.add(view)
    await db.commit()
    return {"id": str(view.id), "name": view.name, "view_type": view.view_type, "config": view.config}


@router.delete("/saved-views/{view_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_view(
    view_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    view = (
        await db.execute(
            select(SavedView).where(
                SavedView.id == view_id,
                SavedView.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not view:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="View not found")
    await db.delete(view)
    await db.commit()
