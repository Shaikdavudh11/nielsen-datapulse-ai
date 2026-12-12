# Development Documentation

Start here:

- `docs/development/LOCAL_SETUP_RUN.md`: end-to-end local setup and runbook
- `docs/development/LOCAL_DEVELOPMENT.md`: backend/frontend development details
- `docs/development/STREAMING_INFRASTRUCTURE.md`: Kafka/Redpanda, PostgreSQL and MinIO
- `docs/development/ETL_PROCESSING.md`: data processing and publication
- `docs/development/DATA_RELIABILITY.md`: reliability rules and incidents
- `docs/development/AI_INVESTIGATION.md`: investigation workflow
- `docs/development/ROOT_CAUSE_ANALYSIS.md`: RCA and impact analysis
- `docs/development/SAFE_REMEDIATION.md`: remediation and recovery verification
- `docs/development/FINOPS_REPORTING.md`: reports and simulated cost intelligence
- `docs/development/FAILURE_TESTING.md`: failure evaluation
- `docs/development/SECURITY_HARDENING.md`: security validation
- `docs/development/TERRAFORM_CICD.md`: Terraform and CI/CD

Common commands:

```bash
cd apps/backend
uv sync --dev
uv run ruff check .
uv run mypy src/datapulse
uv run pytest ../../tests/unit/backend ../../tests/unit/infrastructure
```

```bash
cd apps/frontend
npm ci
npm run dev
npm test
npm run build
```

The frontend production build script uses `next build --webpack`. This avoids a
Turbopack local port-binding failure observed during release-readiness validation
while retaining a verified optimized production build.

Git workflow uses Conventional Commits and local commits. Pushes, tags,
deployments and releases require explicit approval.
