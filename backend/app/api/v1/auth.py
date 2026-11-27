"""Authentication, refresh token rotation, and organization onboarding endpoints."""

import re
import uuid
from datetime import datetime, timedelta, timezone

import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import JWTError
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import ensure_default_roles, get_current_user_only, log_audit_event
from app.core.ai_security import (
    clear_failed_logins,
    is_login_locked_out,
    record_failed_login,
)
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.security import SecurityEvent, UserMFA, UserSession
from app.models.tenant import Membership, Organization, RefreshToken, Role, User
from app.schemas.auth import (
    LoginRequest,
    OrganizationCreate,
    OrganizationOut,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"
    return f"{base}-{uuid.uuid4().hex[:6]}"


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Register a new user and optionally create their initial organization."""
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    roles = await ensure_default_roles(db)
    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    await db.flush()

    org_id = None
    role_name = None
    if payload.organization_name:
        org = Organization(name=payload.organization_name, slug=_slugify(payload.organization_name))
        db.add(org)
        await db.flush()

        membership = Membership(
            user_id=user.id, organization_id=org.id, role_id=roles["owner"].id
        )
        db.add(membership)
        org_id = org.id
        role_name = "owner"
        await log_audit_event(
            db,
            organization_id=org.id,
            action="organization.created",
            resource_type="organization",
            resource_id=str(org.id),
            actor_user_id=user.id,
            request=request,
        )

    jti = str(uuid.uuid4())
    refresh_token = create_refresh_token(
        str(user.id), organization_id=str(org_id) if org_id else None, jti=jti
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=jti,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    await db.commit()

    access_token = create_access_token(
        str(user.id), organization_id=str(org_id) if org_id else None, role=role_name
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        organization_id=org_id,
        role=role_name,
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Authenticate user with brute-force protection, session tracking, and security logging."""
    email_key = payload.email.lower()
    client_ip = request.client.host if request.client else "unknown"
    if is_login_locked_out(email_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again in 5 minutes.",
        )

    res = await db.execute(
        select(User).where(User.email == email_key, User.deleted_at.is_(None))
    )
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        attempts = record_failed_login(email_key)
        if user:
            mem = (
                await db.execute(select(Membership).where(Membership.user_id == user.id))
            ).scalars().first()
            if mem:
                db.add(
                    SecurityEvent(
                        organization_id=mem.organization_id,
                        actor_user_id=user.id,
                        event_type="auth.login_failed",
                        severity="high" if attempts >= 3 else "medium",
                        ip_address=client_ip,
                        summary=f"Failed login attempt ({attempts}) for {email_key}",
                    )
                )
                await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    clear_failed_logins(email_key)

    mem_res = await db.execute(
        select(Membership, Role)
        .join(Role, Membership.role_id == Role.id)
        .where(Membership.user_id == user.id, Membership.is_active.is_(True))
    )
    mem_row = mem_res.first()
    org_id = mem_row[0].organization_id if mem_row else None
    role_name = mem_row[1].name if mem_row else None

    jti = str(uuid.uuid4())
    refresh_token = create_refresh_token(
        str(user.id), organization_id=str(org_id) if org_id else None, jti=jti
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=jti,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.add(
        UserSession(
            user_id=user.id,
            organization_id=org_id,
            jti=jti,
            ip_address=client_ip,
            user_agent=(request.headers.get("user-agent") or "")[:290],
        )
    )
    if org_id:
        await log_audit_event(
            db,
            organization_id=org_id,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
            actor_user_id=user.id,
            request=request,
        )
        db.add(
            SecurityEvent(
                organization_id=org_id,
                actor_user_id=user.id,
                event_type="auth.login_success",
                severity="info",
                ip_address=client_ip,
                summary=f"Successful login by {email_key}",
            )
        )
    await db.commit()

    access_token = create_access_token(
        str(user.id), organization_id=str(org_id) if org_id else None, role=role_name
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        organization_id=org_id,
        role=role_name,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Rotate refresh token and issue a fresh access/refresh pair."""
    try:
        decoded = decode_token(payload.refresh_token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if decoded.get("type") != "refresh" or not decoded.get("jti"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    token_res = await db.execute(
        select(RefreshToken).where(RefreshToken.jti == decoded["jti"])
    )
    stored = token_res.scalar_one_or_none()
    if not stored or stored.revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked or unknown"
        )

    # Revoke old token (rotation)
    stored.revoked = True

    user_id = uuid.UUID(decoded["sub"])
    org_id_str = decoded.get("org_id")
    role_name = None
    if org_id_str:
        mem_res = await db.execute(
            select(Membership, Role)
            .join(Role, Membership.role_id == Role.id)
            .where(
                Membership.user_id == user_id,
                Membership.organization_id == uuid.UUID(org_id_str),
                Membership.is_active.is_(True),
            )
        )
        row = mem_res.first()
        if row:
            role_name = row[1].name

    new_jti = str(uuid.uuid4())
    new_refresh = create_refresh_token(str(user_id), organization_id=org_id_str, jti=new_jti)
    db.add(
        RefreshToken(
            user_id=user_id,
            jti=new_jti,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    await db.commit()

    new_access = create_access_token(str(user_id), organization_id=org_id_str, role=role_name)
    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        organization_id=uuid.UUID(org_id_str) if org_id_str else None,
        role=role_name,
    )


@router.post("/logout")
async def logout(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Revoke refresh token on logout."""
    try:
        decoded = decode_token(payload.refresh_token)
        jti = decoded.get("jti")
    except JWTError:
        jti = None

    if jti:
        res = await db.execute(select(RefreshToken).where(RefreshToken.jti == jti))
        stored = res.scalar_one_or_none()
        if stored:
            stored.revoked = True
            await db.commit()

    return {"detail": "Logged out successfully"}


@router.get("/me", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user_only)):
    """Return currently authenticated user profile."""
    return user


@router.post("/organizations", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
async def create_organization_onboarding(
    payload: OrganizationCreate,
    request: Request,
    user: User = Depends(get_current_user_only),
    db: AsyncSession = Depends(get_db),
):
    """Create a new organization during onboarding and assign caller as owner."""
    roles = await ensure_default_roles(db)
    org = Organization(name=payload.name, slug=_slugify(payload.name), industry=payload.industry)
    db.add(org)
    await db.flush()

    db.add(Membership(user_id=user.id, organization_id=org.id, role_id=roles["owner"].id))
    await log_audit_event(
        db,
        organization_id=org.id,
        action="organization.onboarded",
        resource_type="organization",
        resource_id=str(org.id),
        actor_user_id=user.id,
        request=request,
    )
    await db.commit()
    await db.refresh(org)
    return org


class MFAVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


@router.post("/mfa/setup")
async def setup_totp_mfa(
    user: User = Depends(get_current_user_only),
    db: AsyncSession = Depends(get_db),
):
    """Generate TOTP secret and provisioning URI for authenticator apps."""
    secret = pyotp.random_base32()
    existing = (
        await db.execute(select(UserMFA).where(UserMFA.user_id == user.id))
    ).scalar_one_or_none()
    if existing:
        existing.totp_secret = secret
        existing.is_enabled = False
    else:
        db.add(UserMFA(user_id=user.id, totp_secret=secret, is_enabled=False))
    await db.commit()
    uri = pyotp.totp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="Retenlyx")
    return {"secret": secret, "provisioning_uri": uri}


@router.post("/mfa/verify")
async def verify_and_enable_mfa(
    payload: MFAVerifyRequest,
    user: User = Depends(get_current_user_only),
    db: AsyncSession = Depends(get_db),
):
    """Verify TOTP code and enable MFA for the user."""
    mfa = (
        await db.execute(select(UserMFA).where(UserMFA.user_id == user.id))
    ).scalar_one_or_none()
    if not mfa:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MFA not initialized")
    totp = pyotp.TOTP(mfa.totp_secret)
    if not totp.verify(payload.code, valid_window=1):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid TOTP code")
    mfa.is_enabled = True
    mfa.last_verified_at = datetime.now(timezone.utc)
    await db.commit()
    return {"mfa_enabled": True}


@router.get("/mfa/status")
async def get_mfa_status(
    user: User = Depends(get_current_user_only),
    db: AsyncSession = Depends(get_db),
):
    mfa = (
        await db.execute(select(UserMFA).where(UserMFA.user_id == user.id))
    ).scalar_one_or_none()
    return {"mfa_enabled": bool(mfa and mfa.is_enabled)}


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    reset_token: str
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    """Initiate password reset flow (returns token in dev mode when SMTP is unconfigured)."""
    res = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = res.scalar_one_or_none()
    if not user:
        return {"detail": "If an account exists for that email, a reset link has been prepared."}
    reset_token = create_access_token(
        str(user.id), expires_delta=timedelta(minutes=15)
    )
    return {
        "detail": "Password reset token generated (SMTP unconfigured; use reset_token in development).",
        "reset_token": reset_token if settings.APP_ENV == "development" else None,
    }


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    """Reset password using a valid short-lived reset token."""
    try:
        decoded = decode_token(payload.reset_token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")
    user = (
        await db.execute(select(User).where(User.id == uuid.UUID(decoded["sub"])))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.hashed_password = hash_password(payload.new_password)
    await db.commit()
    return {"detail": "Password updated successfully"}
