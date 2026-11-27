# ChurnIQ — Security Architecture

- **Password Hashing**: `bcrypt` via `passlib`.
- **JWT & Refresh Rotation**: Short-lived HS256 access tokens + single-use refresh tokens tracked by `jti` in `refresh_tokens`; reuse of a rotated token is rejected (`401`).
- **RBAC**: Five roles (`owner`, `admin`, `ml_engineer`, `analyst`, `viewer`) enforced via `require_roles(...)`.
- **Strict Tenant Isolation**: Every query scopes by `ctx.organization.id`. Cross-tenant `X-Organization-ID` spoofing returns `403`.
- **CSV Formula Injection Protection**: Exported cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are neutralized with a leading `'`.
- **Upload & SQL Safety**: `.csv` extension & size limit (`MAX_UPLOAD_SIZE_MB`) checks; parameterized SQLAlchemy ORM queries.
- **Audit Trail**: Auth, customer, dataset, ML approval/promotion, and API key events are recorded in `audit_logs`.
