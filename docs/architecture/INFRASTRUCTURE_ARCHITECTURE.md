# Infrastructure Architecture

## Local

Docker Compose starts PostgreSQL, Redpanda, MinIO, backend API, bootstrap and
consumer processes. The frontend runs separately with `npm run dev`.

## Observability

Prometheus scrapes application metrics. Grafana provisions dashboards and data
sources. Loki is configured for local log exploration. OpenTelemetry is available
through backend configuration.

## Kubernetes

Local Kubernetes manifests exercise deployment and observability behavior. They
are validation artifacts, not a hosted production deployment.

## AWS Blueprint

Terraform under `infrastructure/terraform` defines VPC networking, IAM, ECS
Fargate, RDS PostgreSQL, private S3 artifacts, CloudWatch, budgets, SNS alerts
and optional MSK. Expensive infrastructure is disabled by default and `terraform
apply` requires explicit approval.
