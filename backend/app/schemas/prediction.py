"""Pydantic schemas for predictions, explainability, and retention actions."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SinglePredictionRequest(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    model_version_id: Optional[uuid.UUID] = None
    threshold: Optional[float] = Field(default=None, ge=0.05, le=0.95)
    features: Dict[str, Any] = Field(default_factory=dict)


class ExplanationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    method: str
    base_value: Optional[float]
    positive_contributors: List[Dict[str, Any]]
    negative_contributors: List[Dict[str, Any]]
    summary: str


class RetentionRecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: Optional[uuid.UUID]
    prediction_id: Optional[uuid.UUID]
    rule_id: str
    rule_name: str
    priority: str
    recommended_action: str
    rationale: str
    status: str
    created_at: datetime


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    customer_id: Optional[uuid.UUID]
    model_version_id: uuid.UUID
    external_customer_id: Optional[str]
    batch_id: Optional[str]
    churn_probability: float
    predicted_label: int
    threshold_used: float
    risk_category: str
    health_score: float
    risk_score: float
    created_at: datetime
    explanation: Optional[ExplanationOut] = None
    recommendations: List[RetentionRecommendationOut] = []


class RetentionRecommendationUpdate(BaseModel):
    status: str = Field(pattern="^(pending|accepted|dismissed|completed)$")


class RetentionActionCreate(BaseModel):
    customer_id: uuid.UUID
    recommendation_id: Optional[uuid.UUID] = None
    action_type: str = Field(min_length=2, max_length=120)
    notes: Optional[str] = None
    outcome: Optional[str] = None
