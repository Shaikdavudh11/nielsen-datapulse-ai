# Security Hardening

This security hardening pass validates production-facing controls without
provisioning AWS resources.

## Controls

- API responses add `X-Content-Type-Options`, `Referrer-Policy`,
  `X-Frame-Options`, `Permissions-Policy` and a restrictive
  `Content-Security-Policy`.
- Configuration rejects unsafe production CORS and database TLS settings.
- Secrets remain externalized through environment variables and ignored local
  files; real `.tfvars`, state and plans stay out of Git.
- Remediation execution is approval-gated and records policy snapshots, attempts,
  audit events and recovery checks.
- AI investigation tools are fixed, read-only, evidence-scoped and unable to
  dispatch actions. Provider output cannot create permissions or tool authority.
- CI runs dependency review, `npm audit`, Python dependency audit, CodeQL, Trivy
  filesystem scanning and Trivy image scanning for both application images.
- Terraform keeps support services private and limits application egress to
  managed endpoints, PostgreSQL and Kafka-compatible transport.

## Verification

```bash
cd apps/backend
uv run ruff check . ../../tests/unit/backend ../../tests/unit/infrastructure ../../tests/integration/backend
uv run mypy src/datapulse
uv run pytest ../../tests/unit/backend ../../tests/unit/infrastructure ../../tests/integration/backend/test_application.py
terraform -chdir=../../infrastructure/terraform fmt -check -recursive
terraform -chdir=../../infrastructure/terraform validate
POSTGRES_PASSWORD=placeholder APP_DATABASE_PASSWORD=placeholder OBJECT_SECRET_KEY=placeholder MINIO_ROOT_PASSWORD=placeholder \
  docker compose -f ../../infrastructure/docker/compose.yaml config --quiet
```

Do not run `terraform apply`, push container images, or execute disruptive
remediation from this hardening task without explicit approval.
