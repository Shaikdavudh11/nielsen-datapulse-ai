# Terraform and CI/CD automation

This feature introduces production-style automation without provisioning cloud
resources. Terraform is committed as reviewed infrastructure code; applying it to
AWS requires a separate explicit operator approval and environment-specific state
configuration.

## Terraform scope

The AWS blueprint under `infrastructure/terraform` defines:

- VPC networking with public and private subnets
- optional NAT gateways, disabled by default to avoid idle spend
- ECS Fargate compute for the backend and frontend containers
- RDS PostgreSQL as the primary application database
- private S3 artifact/evidence storage
- IAM roles and policies scoped to task execution, S3 and logs
- CloudWatch log groups, SNS alerts, budget alarms and CPU alarms
- optional Amazon MSK for Kafka-compatible transport, disabled by default because
  it is materially more expensive than the local Redpanda scenario

Environment examples live in `environments/dev` and `environments/prod`. Real
`.tfvars`, Terraform state and generated plans remain ignored by Git.

## CI/CD scope

Pull requests to `main` run the `Pull Request Validation` workflow:

- backend unit/infrastructure tests
- backend Ruff lint and strict mypy
- frontend formatting, linting, type checking and unit tests
- dependency review, `npm audit` and Python dependency audit
- backend and frontend container builds and image scans without pushing
- CodeQL and filesystem security scanning
- Terraform format/init/validate with `-backend=false`
- Docker Compose deployment configuration validation

The final `Required PR checks` job depends on all validation jobs and is the
single status intended for branch protection.

## Branch protection

`.github/rulesets/default-branch.json` is a repository ruleset template for
platforms that support importing rulesets. It requires pull requests, one review,
fresh status checks, and blocks branch deletion and non-fast-forward updates.

## Safety rules

No workflow applies Terraform or pushes images. No workflow uses production AWS
credentials. Cloud deployment remains a reviewed manual promotion after passing
validation.
