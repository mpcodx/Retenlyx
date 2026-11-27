# ChurnIQ — Deployment Guide

## Services (`docker-compose.yml`)
- `postgres`: PostgreSQL 16 with health check and persistent volume `postgres_data`.
- `redis`: Redis 7 for Celery broker/result backend.
- `mlflow`: MLflow 2.19 tracking server on port `5000`.
- `backend`: FastAPI Uvicorn server on port `8000`.
- `celery_worker`: Background ML, drift, and retraining worker.
- `celery_beat`: Periodic scheduler (daily drift checks, weekly retraining eligibility).
- `frontend`: Next.js standalone production server on port `3000`.
- `nginx`: Reverse proxy on port `80` routing `/api/*`, `/health`, `/ready` to backend and `/` to frontend.

## Production Deployment Steps
1. Copy `.env.example` to `.env` and set strong `SECRET_KEY`, `POSTGRES_PASSWORD`, and `ALLOWED_ORIGINS`.
2. Build and start services:
   ```bash
   docker compose up --build -d
   ```
3. Run database migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
4. Verify health:
   ```bash
   curl http://localhost/health && curl http://localhost/ready
   ```
