# Retenlyx — Implementation Plan

## Phases
1. **Audit & Documentation (`docs/PROJECT_AUDIT.md`, `IMPLEMENTATION_PLAN.md`, `PROGRESS.md`)**: Complete inventory and release checklist.
2. **Retenlyx Rebrand**: Update app name, OpenAPI title, TOTP issuer, UI titles, `package.json`, `.env.example`, and `README.md` to **Retenlyx** (*Predict Risk. Discover Why. Protect Revenue.*).
3. **Missing SaaS Flows & Pages**:
   - Backend: `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password`, `GET /api/v1/admin/billing-usage`, `GET /api/v1/admin/integrations`.
   - Frontend: Landing page (`/`), `/forgot-password`, `/settings/billing`, `/integrations`, `/campaigns`, plus sidebar & Command Palette links.
4. **GitHub & DevOps Polish**: `.dockerignore`, `LICENSE` (MIT), `CONTRIBUTING.md`, `Makefile`, `docs/ROADMAP.md`, `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`, updated `.gitignore`.
5. **Final Verification & Secret Scan**: Run `pytest`, `ruff`, `tsc --noEmit`, `next build`, `docker compose config -q`, and secret scan.
