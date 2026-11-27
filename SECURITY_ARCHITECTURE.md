# ChurnIQ — Enterprise Security Architecture

## Authentication & Session Controls
- **Password Hashing**: `bcrypt` via `passlib`.
- **JWT & Refresh Rotation**: Short-lived access tokens + single-use refresh tokens (`jti` tracked in `refresh_tokens`).
- **TOTP MFA**: `pyotp` secret generation & verification (`/api/v1/auth/mfa/setup`, `/mfa/verify`, `/mfa/status`).
- **Brute-Force Protection**: Sliding-window lockout (`MAX_FAILED_ATTEMPTS=5` per `300s`) returning `429 Too Many Requests` and logging `SecurityEvent` alerts.
- **Device Sessions**: `user_sessions` tracking IP/user-agent with per-session revocation (`/api/v1/security/sessions/{id}`).

## Authorization, API & AI Security
- **Strict Tenant Isolation**: Every query scopes by `ctx.organization.id`.
- **RBAC**: `owner`, `admin`, `ml_engineer`, `analyst`, `viewer` enforced server-side via `require_roles(...)`.
- **AI Guardrails** (`app/core/ai_security.py`):
  - Prompt injection detection (`detect_prompt_injection`) on customer communications.
  - PII redaction (`redact_pii` masking emails, phones, card numbers) before storage/VoC extraction.
  - SSRF validation (`validate_external_webhook_url`) blocking private/loopback/link-local IPs.
  - Human authorization gates for external retention actions (`Retention Strategist`, `Campaign Drafting Agent`).
- **Limitations**: Formal regulatory compliance (SOC2/ISO/HIPAA) requires independent external audits and infrastructure KMS/TLS termination at the reverse proxy.
