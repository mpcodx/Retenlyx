# ChurnIQ — Implementation Plan

## Status Legend
- `[x]` Completed

## Phase 0 — Repository Audit
- [x] Inspect workspace and runtime environment (`python3.12`, `node 22`, `docker`, `uv`).
- [x] Create `PROJECT_AUDIT.md`, `IMPLEMENTATION_PLAN.md`, `ARCHITECTURE.md`.

## Phase 1 — Foundation
- [x] Initialize monorepo structure (`backend/`, `frontend/`, `ml/`, `infrastructure/`, `docs/`, `scripts/`).
- [x] Configure Python 3.12 virtual environment and pinned `backend/requirements.txt`.
- [x] Implement Pydantic settings (`app/core/config.py`), logging, security utilities, and SQLAlchemy 2.x async/sync database setup.
- [x] Implement all 17 normalized ORM models + Alembic migration setup.
- [x] Set up FastAPI `/health`, `/ready`, CORS, rate limiting, and Celery worker/beat.

## Phase 2 — Data Engineering
- [x] Implement synthetic Telco-compatible dataset generator (`ml/ingestion/synthetic.py`).
- [x] Implement CSV & PostgreSQL data ingestion (`ml/ingestion/loader.py`).
- [x] Implement schema & quality validation engine (`ml/validation/validator.py`).
- [x] Implement EDA summary generator (`ml/ingestion/eda.py`).
- [x] Implement leak-free feature engineering (`ml/features/engineer.py`) and Scikit-learn `ColumnTransformer` preprocessing (`ml/preprocessing/pipeline.py`).

## Phase 3 — Machine Learning
- [x] Implement Logistic Regression, Random Forest, and XGBoost training with stratified splits, CV, and class imbalance handling (`ml/training/trainer.py`).
- [x] Implement evaluation metrics, calibration, and threshold optimization (`ml/evaluation/metrics.py`).
- [x] Integrate MLflow tracking and `LocalArtifactStore` (`ml/registry/artifact_store.py`).

## Phase 4 — Prediction & Explainability Engine
- [x] Implement SHAP local explainability (`ml/explainability/shap_explainer.py`).
- [x] Implement single & batch prediction and Risk Engine (`ml/prediction/predictor.py`).
- [x] Implement rule-based Retention Recommendation Engine (`services/retention.py`).

## Phase 5 — SaaS Backend APIs
- [x] Implement Auth (register, login, refresh token rotation, logout, onboarding), Customers, Datasets, ML/Registry, Predictions (with CSV export sanitization), Analytics, Monitoring, Retention, and Admin (Team/RBAC, API Keys, Audit Logs, Reports).

## Phase 6 — Frontend Application
- [x] Initialize Next.js 15 + TypeScript + Tailwind CSS + TanStack Query + Recharts + Zod.
- [x] Build all 21 required pages with light/dark theme, loading skeletons, empty states, error banners, and disclaimers.

## Phase 7 — MLOps & Retraining
- [x] Implement PSI/KS data drift detection (`ml/monitoring/drift.py`).
- [x] Implement gated Celery scheduled drift & retraining tasks (`tasks/ml_tasks.py`).

## Phase 8 & 9 — Testing, Security, Deployment & Documentation
- [x] Backend pytest suite (12/12 passing), Frontend `tsc --noEmit` & `next build` (23/23 routes), Docker Compose config validation.
- [x] GitHub Actions CI (`.github/workflows/ci.yml`), Dockerfiles, Nginx config, and all 11 documentation files.
