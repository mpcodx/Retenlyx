"""Pydantic schemas for customer management."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CustomerBase(BaseModel):
    external_customer_id: str = Field(min_length=1, max_length=120)
    full_name: Optional[str] = Field(default=None, max_length=200)
    email: Optional[str] = Field(default=None, max_length=320)
    gender: Optional[str] = None
    senior_citizen: int = Field(default=0, ge=0, le=1)
    partner: Optional[str] = None
    dependents: Optional[str] = None
    tenure: int = Field(default=0, ge=0)
    phone_service: Optional[str] = None
    multiple_lines: Optional[str] = None
    internet_service: Optional[str] = None
    online_security: Optional[str] = None
    online_backup: Optional[str] = None
    device_protection: Optional[str] = None
    tech_support: Optional[str] = None
    streaming_tv: Optional[str] = None
    streaming_movies: Optional[str] = None
    contract: Optional[str] = None
    paperless_billing: Optional[str] = None
    payment_method: Optional[str] = None
    monthly_charges: float = Field(default=0.0, ge=0.0)
    total_charges: float = Field(default=0.0, ge=0.0)
    support_tickets_count: int = Field(default=0, ge=0)
    payment_delays_count: int = Field(default=0, ge=0)
    observed_churn: Optional[bool] = None
    retention_status: str = "monitoring"


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    tenure: Optional[int] = Field(default=None, ge=0)
    contract: Optional[str] = None
    payment_method: Optional[str] = None
    monthly_charges: Optional[float] = Field(default=None, ge=0.0)
    total_charges: Optional[float] = Field(default=None, ge=0.0)
    support_tickets_count: Optional[int] = Field(default=None, ge=0)
    payment_delays_count: Optional[int] = Field(default=None, ge=0)
    observed_churn: Optional[bool] = None
    retention_status: Optional[str] = None


class CustomerNoteCreate(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


class CustomerOut(CustomerBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    latest_churn_probability: Optional[float] = None
    risk_category: Optional[str] = None
    health_score: Optional[float] = None
    risk_score: Optional[float] = None
    notes: List[Dict[str, Any]] = []
    created_at: datetime
    updated_at: datetime


class PaginatedCustomers(BaseModel):
    items: List[CustomerOut]
    total: int
    page: int
    page_size: int
