"""Dataset and DatasetVersion models for versioned data ingestion and validation."""

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Dataset(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    """Logical dataset container owned by an organization."""

    __tablename__ = "datasets"
    __table_args__ = (Index("ix_datasets_org_name", "organization_id", "name"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(40), default="csv", nullable=False
    )  # csv, postgresql, synthetic
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    versions: Mapped[List["DatasetVersion"]] = relationship(back_populates="dataset")


class DatasetVersion(UUIDPrimaryKeyMixin, TimestampMixin, TenantMixin, Base):
    """Immutable snapshot of an uploaded/ingested dataset with validation & EDA reports."""

    __tablename__ = "dataset_versions"
    __table_args__ = (
        Index("ix_dataset_versions_org_ds", "organization_id", "dataset_id"),
    )

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    column_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending, passed, warning, failed
    validation_report: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    eda_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    uploaded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    dataset: Mapped["Dataset"] = relationship(back_populates="versions")
