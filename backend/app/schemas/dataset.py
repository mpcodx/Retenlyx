"""Pydantic schemas for datasets and dataset versions."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class DatasetVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    version_number: int
    file_hash: str
    row_count: int
    column_count: int
    validation_status: str
    validation_report: Dict[str, Any]
    eda_summary: Dict[str, Any]
    created_at: datetime


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    description: Optional[str]
    source_type: str
    is_synthetic: bool
    created_at: datetime
    versions: List[DatasetVersionOut] = []


class SyntheticDatasetRequest(BaseModel):
    name: str = "Synthetic Telco Churn Dataset"
    n_samples: int = 1000
    seed: int = 42
