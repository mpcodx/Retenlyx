"""Customer domain model scoped by organization."""

from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Customer(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    """Enterprise customer profile with subscription attributes, risk state, and retention status."""

    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("organization_id", "external_customer_id", name="uq_customer_org_ext_id"),
        Index("ix_customers_org_risk", "organization_id", "risk_category"),
        Index("ix_customers_org_churn_prob", "organization_id", "latest_churn_probability"),
    )

    external_customer_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)

    # Core Telco / Subscription Features
    gender: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    senior_citizen: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    partner: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    dependents: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    tenure: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    phone_service: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    multiple_lines: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    internet_service: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    online_security: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    online_backup: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    device_protection: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tech_support: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    streaming_tv: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    streaming_movies: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    contract: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    paperless_billing: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    payment_method: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    monthly_charges: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_charges: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Optional engagement / support signals
    support_tickets_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    payment_delays_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extra_attributes: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    # Observed ground-truth label (ONLY from actual business outcome, never from predictions)
    observed_churn: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    # Latest model-estimated risk state
    latest_churn_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_category: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    health_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Retention workflow state
    retention_status: Mapped[str] = mapped_column(
        String(48), default="monitoring", nullable=False
    )  # monitoring, outreach_planned, in_progress, retained, churned
    notes: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
