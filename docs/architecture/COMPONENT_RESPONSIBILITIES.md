# Component Responsibilities

## Frontend

The Next.js frontend provides the operator workspace, health views and API client.
It does not store secrets, execute remediation or make infrastructure decisions.

## Backend

The FastAPI backend is the primary modular monolith. It owns configuration,
health, safe errors, observability, database sessions, module orchestration and
all business behavior.

## Domain Modules

- `audit`: append-only audit records.
- `catalog`: versioned dependency graph.
- `telemetry`: synthetic event contracts, receipts, ETL, reliability snapshots.
- `incidents`: incident episodes, state transitions and downstream impact.
- `investigation`: evidence-based findings, optional provider adapter and RCA.
- `remediation`: action policy, approval, execution history and recovery checks.
- `reporting`: operational, recovery and FinOps reports.
- `failure_testing`: deterministic failure/recovery evaluation.
- `simulation`: synthetic data and RCA fixtures.

Modules depend on other modules only through public interfaces.

## Supporting Infrastructure

PostgreSQL, Redpanda, MinIO, Prometheus, Grafana, Loki, Docker, Kubernetes and
Terraform support the monolith. They are not business microservices.
