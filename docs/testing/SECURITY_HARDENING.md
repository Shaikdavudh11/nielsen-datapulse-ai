# Security Hardening Verification

Verification coverage:

- API security headers on application responses
- safe production configuration validation
- AI prompt-injection resistance for untrusted evidence and forbidden tools
- remediation approval and recovery-verification failure paths
- Terraform storage versioning, lifecycle and explicit application egress
- GitHub Actions dependency, filesystem and image scanning
- absence of workflow image pushes or Terraform apply

Focused local checks:

```bash
cd apps/backend
uv run pytest ../../tests/unit/backend/test_investigation.py
uv run pytest ../../tests/unit/backend/test_investigation_adapters.py
uv run pytest ../../tests/unit/backend/test_remediation.py
uv run pytest ../../tests/unit/infrastructure/test_automation.py
uv run pytest ../../tests/integration/backend/test_application.py
```

The tests use deterministic synthetic fixtures. Passing them does not prove a live
AWS deployment, restore drill, identity provider integration or production
security certification.
