"""Pydantic schemas for authentication, users, and organizations."""

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    organization_name: Optional[str] = Field(default=None, min_length=2, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    organization_id: Optional[uuid.UUID] = None
    role: Optional[str] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    industry: Optional[str] = Field(default=None, max_length=100)


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    industry: Optional[str] = Field(default=None, max_length=100)
    default_churn_threshold: Optional[float] = Field(default=None, ge=0.05, le=0.95)
    high_risk_threshold: Optional[float] = Field(default=None, ge=0.1, le=0.99)
    medium_risk_threshold: Optional[float] = Field(default=None, ge=0.05, le=0.9)
    settings: Optional[Dict[str, Any]] = None


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    industry: Optional[str]
    plan_tier: str
    default_churn_threshold: float
    high_risk_threshold: float
    medium_risk_threshold: float
    settings: Dict[str, Any]
    created_at: datetime
