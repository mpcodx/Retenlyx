# ChurnIQ — System Architecture

## 1. High-Level Overview
ChurnIQ is a multi-tenant SaaS Customer Churn Prediction and Retention Intelligence platform. It separates concerns across four layers:
1. **Presentation Layer (`frontend/`)**: Next.js + TypeScript + Tailwind CSS + Recharts + TanStack Query.
2. **API & SaaS Layer (`backend/app/api/`, `services/`, `repositories/`)**: FastAPI REST API with JWT auth, RBAC, strict `organization_id` tenant isolation, rate limiting, and audit logging.
3. **Async & MLOps Layer (`backend/app/tasks/`, `mlflow`)**: Celery + Redis for background training, bulk predictions, drift monitoring, and scheduled retraining checks; MLflow for experiment tracking and model registry.
4. **ML Core (`backend/app/ml/`)**: Framework-agnostic Python ML modules for ingestion, validation, EDA, leak-free feature engineering, `ColumnTransformer` preprocessing, training (Logistic Regression, Random Forest, XGBoost), evaluation, SHAP explainability, drift detection, and calibrated inference.

## 2. Architecture Diagram

```mermaid
flowchart TB
    User["Enterprise User / Analyst"] --> Nginx["Nginx Reverse Proxy"]
    Nginx --> Frontend["Next.js Frontend (Port 3000)"]
    Nginx --> API["FastAPI Backend (Port 8000)"]

    API --> Auth["JWT Auth & RBAC Middleware"]
    Auth --> Services["Domain Services & Tenant Repositories"]
    Services --> Postgres[("PostgreSQL (Normalized Multi-Tenant DB)")]
    Services --> Redis[("Redis (Cache, Rate Limit, Broker)")]
    Services --> Artifacts["Artifact Store (Local/S3 .joblib & Reports)"]

    API --> CeleryBroker["Redis Task Queue"]
    CeleryBroker --> Worker["Celery Worker (Training, Bulk Predict, Drift)"]
    Beat["Celery Beat (Scheduled Monitoring & Retraining)"] --> CeleryBroker

    Worker --> MLCore["ML Core (Ingestion, Validation, Sklearn/XGBoost, SHAP)"]
    MLCore --> MLflow["MLflow Tracking & Model Registry"]
    MLCore --> Artifacts
    Worker --> Postgres
```

## 3. Multi-Tenant Isolation Model
- Every business entity (`customers`, `datasets`, `dataset_versions`, `training_runs`, `model_versions`, `predictions`, `retention_recommendations`, `retention_actions`, `reports`, `api_keys`, `audit_logs`) carries a non-null `organization_id` foreign key.
- All authenticated requests resolve `current_user` and `current_membership` (scoped to the active `organization_id` from JWT or `X-Organization-ID` / API key).
- Repository methods require `organization_id` explicitly; cross-tenant access returns `404 Not Found` or `403 Forbidden` and never leaks existence.

## 4. Model Lifecycle & Governance

```mermaid
stateDiagram-v2
    [*] --> Development: Training Run Completed
    Development --> Candidate: Passes Validation & Min Metrics
    Candidate --> Approved: Human / Admin Approval Gate
    Approved --> Production: Explicit Promotion (Replaces Prior Prod)
    Production --> Archived: Superseded or Retired
    Candidate --> Archived: Rejected
```

- **No Auto-Deployment**: Drift detection or scheduled retraining creates a `Candidate` model only after passing data validation, minimum sample thresholds, and evaluation gates. Promotion to `Production` requires explicit approval.
- **No Ground-Truth Leakage**: Prediction outputs are never fed back as ground-truth labels for retraining.
