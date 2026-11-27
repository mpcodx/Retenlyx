"""Prediction, explainability, retention recommendation/action, and report models."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Prediction(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Persisted churn prediction record for a customer or batch row."""

    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_predictions_org_created", "organization_id", "created_at"),
        Index("ix_predictions_org_customer", "organization_id", "customer_id"),
    )

    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    model_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False
    )
    external_customer_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    batch_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    churn_probability: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_label: Mapped[int] = mapped_column(nullable=False)  # 0 or 1
    threshold_used: Mapped[float] = mapped_column(Float, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(32), nullable=False)  # Low, Medium, High
    health_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    input_features: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    explanation: Mapped[Optional["PredictionExplanation"]] = relationship(
        back_populates="prediction", uselist=False
    )
    recommendations: Mapped[List["RetentionRecommendation"]] = relationship(
        back_populates="prediction"
    )


class PredictionExplanation(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """SHAP or model-attribution explanation for a single prediction."""

    __tablename__ = "prediction_explanations"

    prediction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("predictions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    method: Mapped[str] = mapped_column(String(48), default="shap", nullable=False)
    base_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    positive_contributors: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    negative_contributors: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    prediction: Mapped["Prediction"] = relationship(back_populates="explanation")


class RetentionRecommendation(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Rule-traceable retention action recommendation generated from risk + customer attributes."""

    __tablename__ = "retention_recommendations"
    __table_args__ = (
        Index("ix_ret_recs_org_status", "organization_id", "status"),
    )

    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    prediction_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("predictions.id", ondelete="CASCADE"), nullable=True
    )
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(160), nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    recommended_action: Mapped[str] = mapped_column(String(255), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending, accepted, dismissed, completed

    prediction: Mapped[Optional["Prediction"]] = relationship(back_populates="recommendations")


class RetentionAction(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Logged retention intervention executed by a team member for future uplift analysis."""

    __tablename__ = "retention_actions"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("retention_recommendations.id", ondelete="SET NULL"),
        nullable=True,
    )
    performed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action_type: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    outcome: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Report(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Generated analytical, executive, or drift report metadata."""

    __tablename__ = "reports"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
