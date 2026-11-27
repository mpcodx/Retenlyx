# Retenlyx — Repository Audit

**Product:** Retenlyx (*Predict Risk. Discover Why. Protect Revenue.*)  
**Audit Date:** 2026-11-27

## 1. Existing Implementation Inventory
- **Backend (`backend/`)**: FastAPI + SQLAlchemy 2.x + Alembic + Celery + Redis + MLflow + Scikit-learn + XGBoost + SHAP + SciPy + PyOTP. 20/20 pytest tests passing across foundation, data engineering, ML pipeline, API integration, advanced intelligence, and enterprise security.
- **Frontend (`frontend/`)**: Next.js 15 App Router + TypeScript strict mode + Tailwind CSS + Apache ECharts + Recharts + TanStack Query + TanStack Table v8 + Framer Motion + React Hook Form + Zod. 35 routes compiled cleanly.
- **Infrastructure**: `docker-compose.yml`, backend/frontend Dockerfiles, Nginx reverse proxy, `.github/workflows/ci.yml`.

## 2. Gaps Identified for Retenlyx Release Readiness
1. **Product Branding**: Currently branded as `ChurnIQ`; needs consistent rebranding to **Retenlyx** across backend config, TOTP issuer, frontend shell, auth pages, and README.
2. **Missing SaaS Pages & Endpoints**:
   - Public Enterprise Landing Page (`/`)
   - Forgot Password & Reset Password (`/forgot-password` + backend endpoints)
   - Billing & Usage Metering (`/settings/billing` + `/api/v1/admin/billing-usage`)
   - Integrations Hub (`/integrations` + `/api/v1/admin/integrations`)
   - Retention Campaign Management (`/campaigns`)
3. **GitHub Readiness**: Missing `.dockerignore`, `LICENSE`, `CONTRIBUTING.md`, `Makefile`, `docs/ROADMAP.md`, and `.github/ISSUE_TEMPLATE/*` + `PULL_REQUEST_TEMPLATE.md`.
4. **Git & Secret Hygiene**: Verify `.gitignore` excludes `.env`, `*.db`, `ml/artifacts/*`, `ml/datasets/*`, `ml/experiments/*`, and `backend/.venv/`.
