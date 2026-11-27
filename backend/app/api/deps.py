"""FastAPI dependencies for authentication, RBAC, tenant isolation, and audit logging."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token, hash_api_key
from app.models.tenant import APIKey, AuditLog, Membership, Organization, Role, User

bearer_scheme = HTTPBearer(auto_error=False)

DEFAULT_ROLES = {
    "owner": "Full organization ownership including billing, team, and model promotion",
    "admin": "Organization administration, team management, and model approval",
    "ml_engineer": "Dataset management, model training, evaluation, and monitoring",
    "analyst": "Customer risk analysis, predictions, and retention workflows",
    "viewer": "Read-only access to dashboards and reports",
}


@dataclass
class TenantContext:
    """Resolved authenticated user + tenant organization + role."""

    organization: Organization
    user: Optional[User]
    role_name: str
    auth_method: str  # jwt or api_key


async def ensure_default_roles(db: AsyncSession) -> Dict[str, Role]:
    """Ensure standard RBAC roles exist in the database."""
    result = await db.execute(select(Role))
    existing = {r.name: r for r in result.scalars().all()}
    for role_name, desc in DEFAULT_ROLES.items():
        if role_name not in existing:
            role = Role(name=role_name, description=desc, permissions=[role_name])
            db.add(role)
            existing[role_name] = role
    await db.flush()
    return existing


async def get_tenant_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    x_organization_id: Optional[str] = Header(default=None, alias="X-Organization-ID"),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    """Authenticate caller via JWT or API key and enforce strict organization membership."""
    # 1. API Key authentication
    if x_api_key:
        key_hash = hash_api_key(x_api_key)
        res = await db.execute(
            select(APIKey).where(APIKey.key_hash == key_hash, APIKey.is_active.is_(True))
        )
        api_key = res.scalar_one_or_none()
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked API key"
            )
        org_res = await db.execute(
            select(Organization).where(
                Organization.id == api_key.organization_id, Organization.deleted_at.is_(None)
            )
        )
        org = org_res.scalar_one_or_none()
        if not org:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization inactive")
        api_key.last_used_at = datetime.now(timezone.utc)
        await db.flush()
        return TenantContext(organization=org, user=None, role_name="ml_engineer", auth_method="api_key")

    # 2. JWT Bearer authentication
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token")

    user_res = await db.execute(
        select(User).where(
            User.id == uuid.UUID(user_id_str),
            User.is_active.is_(True),
            User.deleted_at.is_(None),
        )
    )
    user = user_res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    target_org_str = x_organization_id or payload.get("org_id")
    if not target_org_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active organization selected. Complete organization onboarding.",
        )

    try:
        target_org_id = uuid.UUID(target_org_str)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid organization ID")

    mem_res = await db.execute(
        select(Membership, Organization, Role)
        .join(Organization, Membership.organization_id == Organization.id)
        .join(Role, Membership.role_id == Role.id)
        .where(
            Membership.user_id == user.id,
            Membership.organization_id == target_org_id,
            Membership.is_active.is_(True),
            Organization.deleted_at.is_(None),
        )
    )
    row = mem_res.first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to the requested organization",
        )

    _, org, role = row
    return TenantContext(organization=org, user=user, role_name=role.name, auth_method="jwt")


async def get_current_user_only(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Authenticate user without requiring an organization yet (used during onboarding)."""
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    user_res = await db.execute(
        select(User).where(User.id == uuid.UUID(payload["sub"]), User.is_active.is_(True))
    )
    user = user_res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def require_roles(allowed_roles: Iterable[str]):
    """RBAC dependency factory restricting an endpoint to specific roles."""
    allowed = set(allowed_roles)

    async def _check(ctx: TenantContext = Depends(get_tenant_context)) -> TenantContext:
        if ctx.role_name not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role_name}' lacks permission for this action",
            )
        return ctx

    return _check


async def log_audit_event(
    db: AsyncSession,
    organization_id: uuid.UUID,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_user_id: Optional[uuid.UUID] = None,
    request: Optional[Request] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Persist an immutable audit log entry."""
    ip = request.client.host if request and request.client else None
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip,
        details=details or {},
    )
    db.add(entry)
