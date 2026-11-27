# Retenlyx — Progress Tracker

## Completed
- [x] Multi-tenant SaaS backend (FastAPI, SQLAlchemy 2.x, Alembic, JWT + refresh rotation, RBAC, TOTP MFA, brute-force protection, forgot/reset password, Security Center, SSE real-time events).
- [x] Data platform (messy/headerless CSV auto-cleaner, schema validation, EDA, synthetic generator, customer import).
- [x] ML Engine (Logistic Regression, Random Forest, XGBoost, unsupervised KMeans fallback, SHAP explainability, MLflow registry, approval/promotion/rollback, PSI/KS drift monitoring).
- [x] Advanced Intelligence (What-If Simulator, Causal S/T/X-Learner Uplift, Revenue Leak Intelligence, Customer Digital Twin + VoC, 6 Retention Agents with human approval, MILP Budget Optimizer, Root Cause Explorer, Experiment Lab, Intelligence Graph, Privacy-Preserving Benchmarks, Outcome Feedback).
- [x] Enterprise Frontend (Retenlyx branding, Landing page, Forgot Password, Billing & Usage, Integrations Hub, Campaigns, 38+ routes, Apache ECharts, TanStack Table v8, `Ctrl+K` Command Palette, light/dark themes).
- [x] GitHub readiness (`README.md`, `LICENSE`, `CONTRIBUTING.md`, `Makefile`, `.dockerignore`, `.github/` templates & CI, `docs/`).

## Known Limitations
- Password reset token delivery returns the token in `development` mode when external SMTP is not configured.
- External CRM/ticketing/notification integrations (Salesforce, HubSpot, Zendesk, Intercom, Slack, SMTP) are marked as `unconfigured` until credentials are provided.
- PostgreSQL Row-Level Security (RLS) policies are documented as a v0.3.0 enhancement; tenant isolation is currently enforced at the FastAPI dependency & SQLAlchemy query layer.
