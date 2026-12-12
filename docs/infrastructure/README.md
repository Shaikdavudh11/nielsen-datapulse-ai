# Infrastructure Documentation

## Kafka

Local Kafka-compatible transport is Redpanda in Docker Compose. See
`docs/development/STREAMING_INFRASTRUCTURE.md`.

## Data Processing

Processing is part of the backend modular monolith. The consumer process reuses
the same backend package and domain modules. See
`docs/development/ETL_PROCESSING.md`.

## Kubernetes

Local Kubernetes exercises are documented in
`docs/development/LOCAL_KUBERNETES.md`. Manifests live under
`infrastructure/kubernetes`.

## Prometheus, Grafana And Loki

Monitoring configuration lives under `infrastructure/monitoring`. See
`docs/development/OBSERVABILITY.md`.

## Terraform And AWS

Terraform lives under `infrastructure/terraform`. It is a validation-ready AWS
blueprint, not an applied production deployment. See
`docs/development/TERRAFORM_CICD.md` and `infrastructure/terraform/README.md`.
