"""Real-time System Monitoring via Server-Sent Events (SSE) with heartbeat & deduplication."""

import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context
from app.core.database import AsyncSessionLocal
from app.models.ml import ModelVersion, TrainingRun
from app.models.security import SecurityEvent

router = APIRouter(prefix="/realtime", tags=["Real-Time Monitoring"])


@router.get("/snapshot")
async def get_realtime_snapshot(ctx: TenantContext = Depends(get_tenant_context)):
    """Single-request snapshot fallback when SSE is unavailable."""
    async with AsyncSessionLocal() as db:
        runs = (
            await db.execute(
                select(TrainingRun)
                .where(TrainingRun.organization_id == ctx.organization.id)
                .order_by(desc(TrainingRun.created_at))
                .limit(5)
            )
        ).scalars().all()
        prod_mv = (
            await db.execute(
                select(ModelVersion)
                .where(
                    ModelVersion.organization_id == ctx.organization.id,
                    ModelVersion.stage == "Production",
                )
                .order_by(desc(ModelVersion.created_at))
            )
        ).scalars().first()
        sec_events = (
            await db.execute(
                select(SecurityEvent)
                .where(SecurityEvent.organization_id == ctx.organization.id)
                .order_by(desc(SecurityEvent.created_at))
                .limit(5)
            )
        ).scalars().all()

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "system_health": "healthy",
            "production_model": {
                "name": prod_mv.name,
                "version": prod_mv.version,
                "algorithm": prod_mv.algorithm,
            }
            if prod_mv
            else None,
            "recent_training_jobs": [
                {"id": str(r.id), "status": r.status, "trigger": r.trigger_type} for r in runs
            ],
            "recent_security_events": [
                {"id": str(s.id), "severity": s.severity, "summary": s.summary} for s in sec_events
            ],
        }


@router.get("/stream")
async def stream_realtime_events(
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
):
    """SSE stream with heartbeat and event deduplication."""

    async def event_generator():
        last_payload_hash = None
        while True:
            if await request.is_disconnected():
                break
            async with AsyncSessionLocal() as db:
                runs = (
                    await db.execute(
                        select(TrainingRun)
                        .where(TrainingRun.organization_id == ctx.organization.id)
                        .order_by(desc(TrainingRun.created_at))
                        .limit(5)
                    )
                ).scalars().all()
                sec_events = (
                    await db.execute(
                        select(SecurityEvent)
                        .where(SecurityEvent.organization_id == ctx.organization.id)
                        .order_by(desc(SecurityEvent.created_at))
                        .limit(5)
                    )
                ).scalars().all()
                payload = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "system_health": "healthy",
                    "training_jobs": [
                        {"id": str(r.id), "status": r.status} for r in runs
                    ],
                    "security_alerts": [
                        {"id": str(s.id), "severity": s.severity, "summary": s.summary}
                        for s in sec_events
                    ],
                }
            encoded = json.dumps(payload)
            if encoded != last_payload_hash:
                last_payload_hash = encoded
                yield f"event: system_update\ndata: {encoded}\n\n"
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
