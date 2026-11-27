# Retenlyx — Predict Risk. Discover Why. Protect Revenue.

**Retenlyx** is an enterprise-grade, multi-tenant AI Customer Intelligence, Churn Prediction & Revenue Retention platform built with FastAPI, SQLAlchemy 2.x, Scikit-learn, XGBoost, SHAP, MLflow, Celery, and Next.js 15 + Apache ECharts.

## Core Capabilities
- **Multi-Tenant SaaS Foundation**: Organization isolation, JWT + refresh token rotation, TOTP MFA, brute-force lockout, RBAC, active session revocation, API keys, and immutable audit logs.
- **Data Ingestion & Cleaning**: Messy/headerless CSV auto-cleaner, schema validation, EDA segmentation, synthetic Telco generator, and customer import.
- **Explainable ML & MLOps**: Logistic Regression, Random Forest, XGBoost, and unsupervised KMeans fallback; SHAP explanations; MLflow tracking; approval-gated promotion, rollback, and PSI/KS drift monitoring.
- **Revenue & Causal Intelligence**: Revenue Leak Intelligence (MRR/ARR at risk, CLV), What-If Simulator, Causal S/T/X-Learner Uplift, Retention Experiment Lab, MILP Budget Optimizer, Customer Digital Twin + VoC, Intelligence Graph, and 6 human-approved Retention Agents.
- **Enterprise UI**: 38+ Next.js App Router pages, Apache ECharts with PNG export & fullscreen, TanStack Table v8, `Ctrl+K` Command Palette, and light/dark themes.

## Architecture

```mermaid
flowchart TB
    User["Enterprise User"] --> Nginx["Nginx Reverse Proxy"]
    Nginx --> Frontend["Next.js 15 Frontend (Port 3000)"]
    Nginx --> API["FastAPI Backend (Port 8000)"]
    API --> Postgres[("PostgreSQL (Multi-Tenant DB)")]
    API --> Redis[("Redis (Broker / Cache)")]
    API --> MLflow["MLflow Registry"]
    Worker["Celery Worker & Beat"] --> API
```

## Local Development Quickstart

### Option 1: Docker Compose
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
```

### Option 2: Local Dev (Python 3.12 + Node 22)
```bash
# Backend
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

## Documentation
- [Project Audit](docs/PROJECT_AUDIT.md) | [Implementation Plan](docs/IMPLEMENTATION_PLAN.md) | [Progress](docs/PROGRESS.md)
- [Architecture](ARCHITECTURE.md) | [Advanced Intelligence](ADVANCED_INTELLIGENCE_ARCHITECTURE.md) | [Database Schema](DATABASE_SCHEMA.md)
- [ML Pipeline](ML_PIPELINE.md) | [Custom Pipeline Guide](CUSTOM_PIPELINE_GUIDE.md) | [API Documentation](API_DOCUMENTATION.md)
- [Security Architecture](SECURITY_ARCHITECTURE.md) | [Threat Model](SECURITY_THREAT_MODEL.md) | [Deployment](DEPLOYMENT.md)
- [Testing Report](TESTING_REPORT.md) | [Roadmap](docs/ROADMAP.md)
