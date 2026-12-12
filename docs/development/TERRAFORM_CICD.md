# Terraform And CI/CD

The AWS Terraform blueprint is in `infrastructure/terraform`. It is intended for
review, validation and future approved deployment exercises. Do not run
`terraform apply` without explicit approval.

Offline validation:

```bash
terraform -chdir=infrastructure/terraform fmt -check -recursive
terraform -chdir=infrastructure/terraform init -backend=false
terraform -chdir=infrastructure/terraform validate
```

The pull request workflow is `.github/workflows/pr-validation.yml`. It validates:

- backend tests, linting and type checking
- frontend tests, formatting, linting and type checking
- dependency scanning
- backend and frontend container builds and image scans
- CodeQL and filesystem security scanning
- Terraform and Docker Compose deployment validation

Branch protection is represented by `.github/rulesets/default-branch.json` where
repository ruleset import is supported. The intended required status check is
`Required PR checks`.
