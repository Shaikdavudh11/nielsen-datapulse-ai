# Terraform And CI/CD Verification

Verification coverage:

- Terraform files exist for networking, IAM, compute, storage and monitoring
- expensive AWS services are disabled by default in environment examples
- Terraform state, plans and real `.tfvars` files remain ignored
- GitHub Actions define pull request validation jobs for backend, frontend,
  dependencies, containers, security and deployment validation
- backend and frontend container images are scanned after local CI builds
- Terraform storage and network hardening controls are asserted offline
- workflows validate deployments without `terraform apply` or image pushes
- branch protection ruleset requires the aggregate `Required PR checks` job

Focused local check:

```bash
uv run pytest ../../tests/unit/infrastructure/test_automation.py
```

If Terraform is installed, run the offline Terraform commands documented in
`docs/development/TERRAFORM_CICD.md`. Do not provision AWS resources without
explicit approval.
