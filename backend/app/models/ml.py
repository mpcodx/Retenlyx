"""ML training run and model registry version models."""

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class TrainingRun(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Tracks an ML training job, hyperparameters, dataset version, and MLflow run."""

    __tablename__ = "training_runs"
    __table_args__ = (Index("ix_training_runs_org_status", "organization_id", "status"),)

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dataset_versions.id", ondelete="RESTRICT"), nullable=False
    )
    triggered_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    trigger_type: Mapped[str] = mapped_column(
        String(40), default="manual", nullable=False
    )  # manual, scheduled, drift_triggered
    status: Mapped[str] = mapped_column(
        String(32), default="queued", nullable=False
    )  # queued, running, completed, failed
    mlflow_experiment_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    mlflow_run_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    random_seed: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    comparison_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ModelVersion(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Registered ML model version with governance stage and evaluation metrics."""

    __tablename__ = "model_versions"
    __table_args__ = (
        Index("ix_model_versions_org_stage", "organization_id", "stage"),
    )

    training_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("training_runs.id", ondelete="CASCADE"), nullable=False
    )
    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dataset_versions.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # logistic_regression, random_forest, xgboost
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    stage: Mapped[str] = mapped_column(
        String(32), default="Development", nullable=False
    )  # Development, Candidate, Approved, Production, Archived
    approval_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending, approved, rejected
    approved_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mlflow_model_uri: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    code_version: Mapped[str] = mapped_column(String(64), default="0.1.0", nullable=False)
    optimal_threshold: Mapped[float] = mapped_column(Float, default=0.50, nullable=False)

    hyperparameters: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    feature_importance: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    baseline_stats: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    training_run: Mapped["TrainingRun"] = relationship()
