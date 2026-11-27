# ChurnIQ — MLOps & Real-Time Observability

## MLOps Observability Center (`/ml/observability`)
- Displays current Production model, version, ROC-AUC, Brier score, threshold optimization curve, calibration curve, and test-set confusion matrix.
- Supports **Model Rollback** (`POST /api/v1/ml/models/{id}/rollback`) to any previously approved model version.

## Real-Time Monitoring (`/api/v1/realtime/stream` & `/snapshot`)
- Server-Sent Events (SSE) stream with 5-second heartbeat (`: heartbeat`) and payload deduplication.
- Graceful polling fallback (`/api/v1/realtime/snapshot`) used by the Observability UI.
