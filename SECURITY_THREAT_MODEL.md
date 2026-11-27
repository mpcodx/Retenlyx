# ChurnIQ — Security Threat Model

| Threat | Mitigation Implemented | Residual Risk / Dependency |
|---|---|---|
| Cross-Tenant Data Leak | Non-null `organization_id` on all tenant tables + `get_tenant_context` membership check | Requires PostgreSQL RLS if direct SQL access is granted outside FastAPI |
| Credential Brute Force | Sliding-window lockout (`429`) + `SecurityEvent` high-severity alerting | Per-process memory tracker; use Redis store for multi-worker prod |
| Token Replay / Hijack | Single-use refresh token rotation (`jti`) + `UserSession` revocation | Short access token TTL (`30m`) |
| Prompt Injection / PII Leak | `detect_prompt_injection` + `redact_pii` on communication ingestion | Deterministic regex/pattern checks; update patterns as new vectors emerge |
| CSV Formula Injection | `sanitize_csv_cell` prefixes `=`, `+`, `-`, `@`, `\t`, `\r` with `'` on all exports | Applied on prediction & security event CSV exports |
| SSRF via Webhooks | `validate_external_webhook_url` rejects private/loopback/link-local IPs | DNS rebinding requires egress firewalling at container/VPC level |
