# ChurnIQ — Project Audit (Phase 0)

**Audit Date:** 2026-11-27  
**Workspace:** `/home/dev/Videos/ML`

## 1. Repository State
- The workspace `/home/dev/Videos/ML` is currently empty (greenfield initialization).
- No existing source code, configuration files, git history, or database schemas exist.

## 2. Host Environment & Runtime Capabilities
| Component | Version / Status | Notes |
|---|---|---|
| OS | Linux (x86_64) | Development host |
| Python 3.12 | `3.12.15` (`/home/dev/.local/bin/python3.12`) | Recommended target for backend & ML compatibility |
| Python 3.14 | `3.14.4` (`/usr/bin/python3`) | System default; 3.12 preferred for ML wheel stability |
| `uv` | Installed (`/home/dev/.local/bin/uv`) | Fast Python package & venv management |
| Node.js | `v22.22.1` | Suitable for Next.js 15 / React 19 or 18 |
| npm | `9.2.0` | Frontend package manager |
| Docker | `29.10.1` | Daemon running and available |
| Docker Compose | `v5.8.0` | Multi-service orchestration available |
| Local Postgres / Redis | Not installed on host | Will run via Docker Compose or SQLite for isolated unit tests |

## 3. Architectural & Dependency Risks Identified
1. **Python ML Stack Compatibility**: `shap`, `xgboost`, `imbalanced-learn`, `scikit-learn`, and `mlflow` have native extensions. Using Python 3.12 with pinned, mutually compatible versions in `backend/requirements.txt` prevents build failures.
2. **PostgreSQL & Multi-Tenancy**: Every tenant-owned table must enforce `organization_id` scoping at the repository/service layer and include composite indexes `(organization_id, ...)`.
3. **ML Artifact & Experiment Storage**: Model binaries (`.joblib`) and SHAP background datasets must be stored outside PostgreSQL via a storage abstraction (`LocalArtifactStore` for local/Docker volume, extensible to S3) and tracked in MLflow.
4. **Celery & Async FastAPI**: FastAPI uses async SQLAlchemy (`asyncpg` / `aiosqlite` for tests), while Celery workers and ML pipelines run synchronously (`psycopg2` / `sqlite3`). Database session factories must cleanly support both async web requests and sync worker/ML tasks.
5. **Frontend / Backend Integration**: Next.js App Router with TypeScript, Tailwind CSS, TanStack Query, React Hook Form + Zod, and Recharts. CORS and JWT refresh token rotation must work seamlessly across `localhost:3000` (dev) and Nginx reverse proxy (prod).

## 4. Phase 0 Conclusion
Environment is ready for greenfield initialization of the ChurnIQ monorepo using Python 3.12, Node 22, and Docker Compose.
