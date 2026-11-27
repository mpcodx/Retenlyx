"""Aggregate API v1 router."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    analytics,
    auth,
    customers,
    datasets,
    intelligence,
    ml,
    monitoring,
    predictions,
    realtime,
    retention,
    security_center,
)

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(auth.router)
api_v1_router.include_router(customers.router)
api_v1_router.include_router(datasets.router)
api_v1_router.include_router(ml.router)
api_v1_router.include_router(predictions.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(monitoring.router)
api_v1_router.include_router(retention.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(intelligence.router)
api_v1_router.include_router(security_center.router)
api_v1_router.include_router(realtime.router)
