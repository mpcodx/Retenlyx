"""Pydantic schemas for team management, API keys, audit logs, and reports."""

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class TeamMemberOut(BaseModel):
    membership_id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class InviteMemberRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    role: str = Field(default="analyst", pattern="^(owner|admin|ml_engineer|analyst|viewer)$")
    temporary_password: str = Field(default="ChangeMe!2026", min_length=8)


class APIKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class APIKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    is_active: bool
    last_used_at: Optional[datetime]
    created_at: datetime


class APIKeyCreatedOut(APIKeyOut):
    raw_key: str


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: Optional[uuid.UUID]
    action: str
    resource_type: str
    resource_id: Optional[str]
    ip_address: Optional[str]
    details: Dict[str, Any]
    created_at: datetime


class ReportCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    report_type: str = Field(default="executive_summary")


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    report_type: str
    payload: Dict[str, Any]
    created_at: datetime
