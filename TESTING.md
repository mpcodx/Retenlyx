# ChurnIQ — Testing Guide

## Backend Tests (`pytest`)
Covers foundation security/ORM, data engineering (synthetic, validation, EDA, leak-free features, preprocessing), full ML pipeline (training, evaluation, SHAP, retention, drift), and API integration (auth rotation, tenant isolation, E2E training → approval → promotion → prediction → CSV export).

```bash
cd backend
.venv/bin/pytest -v
```

## Frontend Verification
```bash
cd frontend
npm run typecheck
npm run build
```

## Docker Compose Validation
```bash
docker compose config -q
```
