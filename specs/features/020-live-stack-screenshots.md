# Feature Spec: Live Local Stack Telemetry & Verified UI Screenshots

## Summary

Expose live PostgreSQL receipt/ETL-job counters and MinIO object-storage status safely across the modular monolith API and Next.js operator workspace, distinguishing `"live_local_stack"` from `"standalone_demo"`, and capture verified desktop and mobile screenshots of every core operator workspace for project documentation.

## Architectural Constraints

1. **Modular Monolith Boundary**: All PostgreSQL queries (`telemetry_receipts`, `etl_processing_jobs`, `telemetry_consumers`) remain encapsulated inside `datapulse.modules.telemetry.stack_stats`, re-exported via `datapulse.modules.telemetry.public`. API routes (`platform_pipelines.py`, `platform.py`) never import internal telemetry models directly.
2. **Honest Runtime Disclosure**:
   - `stack_mode` is `"live_local_stack"` **only** when PostgreSQL connectivity/schema is verified AND either MinIO object storage responds cleanly or live consumer/receipt/ETL records are active.
   - Otherwise `stack_mode` is `"standalone_demo"`.
   - Unconfigured or unreachable dependencies never raise HTTP 500 or leak connection strings, credentials, or stack traces.
3. **Read-Only Bounded Probes**:
   - MinIO listing uses bounded iteration (capping sample keys to 5 and total counted items to at most 1,000) with short timeouts.
   - Database count queries use bounded SQL `COUNT(*)` aggregates inside existing transaction management.

## Verification Plan

- Backend unit tests covering both `"standalone_demo"` (default without Postgres/MinIO) and `"live_local_stack"` (with fake `Database` + fake `ObjectStore` stats) plus graceful degradation when object storage or database raises errors.
- Frontend unit tests verifying `"Live Local Stack"` vs `"Standalone Demo"` rendering in `PipelinesWorkspace` and `SystemPosturePanel`.
- Playwright headless Chromium screenshot capture against the real FastAPI backend + built Next.js production server across desktop (`1440x1000`) and mobile (`390x844`) viewports saved to `docs/assets/` and embedded in `README.md` and `docs/FINAL_PROJECT_REPORT.md`.
