# ChurnIQ — Troubleshooting

- **Backend `ModuleNotFoundError: No module named 'app'`**: Run `pytest` or `uvicorn` from inside `backend/` where `pytest.ini` sets `pythonpath = .`.
- **MLflow connection refused in local dev**: Ensure `MLFLOW_TRACKING_URI=file:./ml/experiments` is set when running without the MLflow Docker container. The trainer also falls back gracefully to local artifact tracking.
- **Database migrations**: Run `cd backend && .venv/bin/alembic upgrade head` before starting `uvicorn` against a fresh database.
- **Frontend 401 loop**: Clear `localStorage` (`churniq_access_token`, `churniq_refresh_token`) and sign in again at `/login`.
