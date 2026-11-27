# ChurnIQ — Database Schema

All tables use UUID4 primary keys, UTC timestamps (`created_at`, `updated_at`), and `organization_id` foreign keys on all tenant-owned entities.

## Entity Relationship Diagram

```mermaid
erDiagram
    organizations ||--o{ memberships : has
    users ||--o{ memberships : belongs_to
    roles ||--o{ memberships : defines
    organizations ||--o{ customers : owns
    organizations ||--o{ datasets : owns
    datasets ||--o{ dataset_versions : versions
    dataset_versions ||--o{ training_runs : feeds
    training_runs ||--o{ model_versions : produces
    model_versions ||--o{ predictions : scores
    customers ||--o{ predictions : receives
    predictions ||--o| prediction_explanations : explains
    predictions ||--o{ retention_recommendations : triggers
    customers ||--o{ retention_actions : logs
    organizations ||--o{ api_keys : issues
    organizations ||--o{ audit_logs : records
    organizations ||--o{ reports : stores
```

## Core Tables
- `organizations`, `users`, `roles`, `memberships`, `refresh_tokens`, `api_keys`, `audit_logs`
- `customers` (with `observed_churn` strictly separated from `latest_churn_probability`)
- `datasets`, `dataset_versions`
- `training_runs`, `model_versions` (artifacts stored outside DB via `LocalArtifactStore`)
- `predictions`, `prediction_explanations`, `retention_recommendations`, `retention_actions`, `reports`
