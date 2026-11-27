# Contributing to Retenlyx

1. Fork the repository and create a feature branch (`git checkout -b feat/your-feature`).
2. Follow clean separation of concerns: keep ML logic in `backend/app/ml/`, domain services in `backend/app/services/`, and API routes in `backend/app/api/v1/`.
3. Never commit secrets, `.env` files, customer datasets, or model binaries.
4. Run all checks before opening a PR:
   - `cd backend && .venv/bin/pytest -v`
   - `cd frontend && npm run typecheck && npm run build`
5. Update `docs/PROGRESS.md` and relevant documentation for any new features or migrations.
