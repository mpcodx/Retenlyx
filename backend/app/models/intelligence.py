"""Normalized ORM models for ChurnIQ Advanced Intelligence Expansion."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class CustomerEvent(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Chronological provenance-tracked customer event for Digital Twin."""

    __tablename__ = "customer_events"
    __table_args__ = (
        Index("ix_customer_events_org_cust_time", "organization_id", "customer_id", "occurred_at"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # subscription, billing, usage, support, feedback, prediction, intervention, outcome
    source: Mapped[str] = mapped_column(String(80), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class CustomerCommunication(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Authorized customer communication & Voice of Customer NLP extractions."""

    __tablename__ = "customer_communications"
    __table_args__ = (
        Index("ix_cust_comm_org_cust", "organization_id", "customer_id"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    channel: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # support_ticket, email, survey, feedback_form, call_transcript
    source_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Extracted VoC signals
    sentiment_label: Mapped[str] = mapped_column(String(32), default="neutral", nullable=False)
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    topics: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    complaints: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    feature_requests: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    competitor_mentions: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    cancellation_intent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unresolved_issue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class RetentionExperiment(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """A/B or multi-arm retention experiment."""

    __tablename__ = "retention_experiments"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="running", nullable=False
    )  # draft, running, completed, stopped
    arms: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    target_sample_size: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    confidence_level: Mapped[float] = mapped_column(Float, default=0.95, nullable=False)


class ExperimentAssignment(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Tracks customer arm assignment and observed outcome in an experiment."""

    __tablename__ = "experiment_assignments"
    __table_args__ = (
        UniqueConstraint("experiment_id", "customer_id", name="uq_exp_cust"),
    )

    experiment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("retention_experiments.id", ondelete="CASCADE"), nullable=False
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    arm_name: Mapped[str] = mapped_column(String(64), nullable=False)  # control, treatment_a, ...
    propensity_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    intervention_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    observed_retained: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    revenue_outcome: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


class AgentExecution(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Multi-agent orchestration log with idempotency and human approval gate."""

    __tablename__ = "agent_executions"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_agent_org_idemp"),
        Index("ix_agent_exec_org_status", "organization_id", "approval_status"),
    )

    agent_name: Mapped[str] = mapped_column(String(80), nullable=False)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), default="pending_approval", nullable=False
    )  # auto_executed, pending_approval, approved, rejected, executed
    approved_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    input_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    proposed_external_action: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class IntelligenceEdge(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """PostgreSQL-backed graph edge for Customer Intelligence Graph."""

    __tablename__ = "intelligence_edges"
    __table_args__ = (
        Index("ix_intel_edges_org_src", "organization_id", "source_type", "source_id"),
    )

    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(String(120), nullable=False)
    relation: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(120), nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class OutcomeFeedback(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Verified outcome feedback linking prediction -> intervention -> observed outcome."""

    __tablename__ = "outcome_feedback"
    __table_args__ = (
        Index("ix_outcome_feedback_org_cust", "organization_id", "customer_id"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    prediction_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("predictions.id", ondelete="SET NULL"), nullable=True
    )
    model_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    predicted_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recommended_intervention: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    actual_intervention: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    intervention_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    customer_response: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    actual_churned: Mapped[bool] = mapped_column(Boolean, nullable=False)
    revenue_outcome: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
