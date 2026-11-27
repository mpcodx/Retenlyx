# ChurnIQ — Testing & Verification Report

## Automated Test Suites
1. **Backend (`backend/.venv/bin/pytest`)**: **20/20 tests passing**:
   - `test_foundation.py`: password hashing, JWT tokens, API key generation, CSV sanitization, ORM metadata, `/health`.
   - `test_data_engineering.py`: synthetic generator, CSV loader, validation, EDA, leak-free features, preprocessing, messy/headerless CSV cleaning.
   - `test_ml_pipeline.py`: multi-model training, evaluation, SHAP explainability, retention rules, PSI/KS drift detection.
   - `test_api_integration.py`: refresh token rotation, strict tenant isolation, E2E training → approval → promotion → prediction → CSV export.
   - `test_intelligence_expansion.py`: causal S/T/X-learners, experiment sample size & significance, MILP optimizer, VoC/revenue/simulator/privacy benchmarks, intelligence API E2E + tenant isolation.
   - `test_enterprise_security.py`: prompt injection defense, PII redaction, SSRF validation, TOTP MFA setup/verify, brute-force lockout (`429`), Security Center events/export, real-time snapshot, request tracing headers, saved views.
2. **Frontend (`npm run typecheck && npm run build`)**:
   - TypeScript `tsc --noEmit`: **0 errors**.
   - Next.js 15 production build: **33/33 routes compiled cleanly**.
