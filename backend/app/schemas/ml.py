"""Pydantic schemas for ML training runs and model registry."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TrainRequest(BaseModel):
    dataset_version_id: uuid.UUID
    algorithms: List[str] = Field(
        default=["logistic_regression", "random_forest", "xgboost"]
    )
    random_seed: int = 42
    cv_folds: int = Field(default=3, ge=2, le=10)
    trigger_type: str = "manual"
    hyperparameters: Dict[str, Any] = Field(default_factory=dict)


class TrainingRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    dataset_version_id: uuid.UUID
    trigger_type: str
    status: str
    mlflow_experiment_id: Optional[str]
    mlflow_run_id: Optional[str]
    random_seed: int
    config: Dict[str, Any]
    comparison_summary: Dict[str, Any]
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime


class ModelVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    training_run_id: uuid.UUID
    dataset_version_id: uuid.UUID
    name: str
    algorithm: str
    version: str
    stage: str
    approval_status: str
    approved_at: Optional[datetime]
    code_version: str
    optimal_threshold: float
    hyperparameters: Dict[str, Any]
    metrics: Dict[str, Any]
    feature_importance: Dict[str, Any]
    created_at: datetime


class ModelApproveRequest(BaseModel):
    approved: bool = True
    notes: Optional[str] = None
