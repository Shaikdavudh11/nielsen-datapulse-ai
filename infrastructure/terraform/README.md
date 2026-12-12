# Terraform AWS Blueprint

This directory contains reviewed Terraform definitions for a production-style AWS
deployment of the same modular monolith. These files do not provision anything by
themselves. Running `terraform apply` requires explicit operator approval and an
environment-specific state backend.

Included resources:

- VPC, public/private subnets, route tables, optional NAT gateways
- least-privilege IAM roles for ECS task execution and runtime S3/log access
- ECS Fargate cluster, backend API task, frontend task and services
- private S3 artifact/evidence bucket with public access blocked and encryption
- RDS PostgreSQL with managed master password, backups and prod deletion protection
- CloudWatch log groups, SNS alerts, budget alarm and CPU alarms
- optional Amazon MSK cluster, disabled by default because it is expensive

Cost controls:

- `enable_nat_gateway = false` by default
- `enable_msk = false` by default
- small reviewed default task sizes and RDS instance classes
- monthly AWS Budget definition
- example environment files are checked in, real `.tfvars` files are ignored
- runtime secret ARNs are variables; secret values are never committed

Validation without provisioning:

```bash
terraform -chdir=infrastructure/terraform fmt -check -recursive
terraform -chdir=infrastructure/terraform init -backend=false
terraform -chdir=infrastructure/terraform validate
```

Do not store secrets or real state files in this repository.
