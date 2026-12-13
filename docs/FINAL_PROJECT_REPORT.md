# Final Project Report

Date: 2026-12-13

## 1. Project Overview

Nielsen DataPulse AI is an independent portfolio DataOps platform for synthetic
cloud infrastructure and data pipeline reliability. It monitors a fictional media
event pipeline, detects reliability failures, investigates incidents, ranks root
cause hypotheses, assesses downstream impact, controls remediation and verifies
recovery.

The project is inspired by public Nielsen business context. It is not affiliated
with, endorsed by or adopted by Nielsen, and it does not use private Nielsen data
or infrastructure.

## 2. Problem Statement

Data pipelines fail through lag, stale data, schema drift, bad records, incomplete
datasets, unavailable dependencies and infrastructure faults. Operators need an
evidence-backed way to detect failures, understand impact, approve safe recovery
actions and verify that recovery is real.

## 3. Architecture

The system is a modular monolith:

- one public Git repository
- one Next.js frontend
- one FastAPI backend
- one PostgreSQL database
- internal domain modules with public interfaces
- supporting Redpanda, MinIO, Prometheus, Grafana, Loki, Docker, Kubernetes and
  Terraform infrastructure

```mermaid
flowchart LR
    UI[Next.js Operator Workspace] --> API[FastAPI Modular Monolith]
    API --> DB[(PostgreSQL)]
    API --> Kafka[Redpanda / Kafka API]
    API --> Obj[(MinIO / S3 Artifacts)]
    API --> Obs[Metrics Logs Traces]
    Obs --> Prom[Prometheus]
    Obs --> Loki[Loki]
    Prom --> Grafana[Grafana]
```

## 4. Technology Decisions

- Next.js, React, TypeScript and Tailwind for the operator workspace.
- FastAPI, Pydantic, SQLAlchemy and Alembic for backend and persistence.
- PostgreSQL for durable domain state and audit history.
- Redpanda/Kafka API for local streaming.
- MinIO/S3-style storage for artifacts and evidence.
- Prometheus, Grafana, Loki and OpenTelemetry for observability.
- Terraform for a production-style AWS blueprint.
- GitHub Actions for PR validation.

## 5. Implemented Capabilities

- application foundation and health endpoints
- PostgreSQL schema, migrations and append-only audit
- synthetic event generation and Kafka-compatible ingestion
- deterministic ETL processing and dataset publication
- reliability rules and incident classification
- evidence-based AI investigation with fixed read-only tools
- temporal root cause analysis and downstream impact
- approval-gated remediation and recovery verification
- operational, quality, remediation, recovery and simulated FinOps reports
- security hardening and assessment
- repeatable synthetic failure evaluation
- Terraform and CI/CD validation

## 6. Infrastructure

Local infrastructure is Docker Compose. Kubernetes files support local staged
observability exercises. Terraform defines VPC networking, IAM, ECS Fargate, RDS
PostgreSQL, private S3 artifacts, CloudWatch, budgets, SNS alerts and optional
MSK. Expensive resources are disabled by default and no `terraform apply` is
authorized without explicit approval.

## 7. AI Capabilities

The investigation agent collects bounded evidence, validates tool output and
produces cited findings. The model cannot choose arbitrary tools, URLs, SQL,
shell commands, credentials, cloud accounts or remediation actions. Prompt
injection in logs and external payloads is treated as untrusted data.

## 8. Testing Methodology

Testing includes:

- backend unit and integration tests
- frontend format, lint, type and unit tests
- infrastructure safety tests
- Terraform format and validation
- Docker Compose configuration validation
- deterministic demos for reporting, remediation, RCA and failure evaluation
- documentation link checks
- tracked-file secret scans

## 9. Failure Simulation Results

`datapulse.failure_evaluation_demo --format markdown` produced deterministic
synthetic results:

- scenario count: 15
- detected count: 15
- rule detection count: 13
- diagnosis accuracy rate: 1.0
- downstream impact accuracy rate: 1.0
- remediation success count: 1
- recovery verified count: 1
- false positives total: 0

These are synthetic evaluation results, not production chaos-test measurements.

## 10. Reliability Measurements

Reliability checks cover consumer lag, pipeline freshness, ETL failure, schema
drift, duplicate records, missing records, processing throughput and dataset
completeness. Local tests verify successful and unsuccessful recovery scenarios.
No production uptime, latency, scale or availability SLA has been measured.

## 11. Security Controls

Implemented controls include defensive API headers, strict config validation,
Pydantic schemas, SQLAlchemy repositories, append-only audit, ignored local
secrets, CI dependency/container scans, Terraform least privilege, private
support services, AI tool allowlists and prompt-injection tests.

Hosted authentication/RBAC and live restore drills remain release gates.

## 12. Known Limitations

- Hosted identity/RBAC is not implemented.
- Full incident/remediation UI is not implemented.
- Terraform has been validated but not applied.
- Public release publication is pending explicit push/release approval.
- Failure evaluation is synthetic and deterministic.
- Live runtime probes distinguish connected local PostgreSQL + MinIO + Redpanda (`Live Local Stack`) from `Standalone Demo` mode cleanly.
- No production SLA, load test or AWS billing claim is made.

## 13. Future Improvements

- hosted OIDC authentication and RBAC
- live restore drills in an approved environment
- production image signing and registry promotion
- release tagging and GitHub release publication after push approval
- optional live model evaluation with provider governance

## 14. Screenshots And Architecture Diagrams

Architecture diagrams are included as Mermaid diagrams in this report and in
architecture specifications. Verified Playwright Chromium screenshots of the
running Next.js + FastAPI operator workspace are stored under `docs/assets/`:

- `docs/assets/overview-desktop.png` and `docs/assets/overview-mobile.png`
- `docs/assets/workbench-desktop.png`
- `docs/assets/pipelines-desktop.png`
- `docs/assets/investigations-desktop.png`
- `docs/assets/recovery-desktop.png`
- `docs/assets/reports-desktop.png`
- `docs/assets/evaluations-desktop.png`
- `docs/assets/system-desktop.png`

![Overview desktop workspace](assets/overview-desktop.png)
![Incident workbench desktop](assets/workbench-desktop.png)
![Pipelines and live telemetry desktop](assets/pipelines-desktop.png)
![Investigations and topology desktop](assets/investigations-desktop.png)

## Final Validation Record

Release-readiness local validation completed on 2026-12-13 with these outcomes:

- Backend clean install: `uv sync --frozen --dev` passed.
- Frontend clean install: `npm ci` passed after network approval; npm reported 0
  vulnerabilities.
- Backend lint: `uv run ruff check . ../../tests/unit/backend
  ../../tests/unit/infrastructure ../../tests/integration/backend` passed.
- Backend type check: `uv run mypy src/datapulse` passed.
- Backend/infrastructure/integration tests: `uv run pytest ../../tests/unit/backend
  ../../tests/unit/infrastructure ../../tests/integration/backend` passed with
  203 passed and 74 skipped.
- Frontend formatting: `npm run format:check` passed.
- Frontend lint: `npm run lint` passed.
- Frontend type check: `npm run typecheck` passed.
- Frontend unit tests: `npm test` passed with 3 files and 33 tests.
- Frontend production build: `npm run build` passed after switching the build
  script to `next build --webpack` because Turbopack failed on local port binding
  in this environment.
- Terraform formatting: `terraform -chdir=infrastructure/terraform fmt -check
  -recursive` passed.
- Terraform validation: `terraform -chdir=infrastructure/terraform validate`
  passed.
- Docker Compose config: `docker compose -f infrastructure/docker/compose.yaml
  config --quiet` passed with placeholder secrets.
- Docker startup: `python3 scripts/local_stack.py build` and
  `python3 scripts/local_stack.py up` passed after Docker metadata access was
  approved.
- Application functionality: `python3 scripts/local_stack.py verify` passed:
  20 synthetic events were delivered, processed, stored and retrieved; replay
  preserved objects; two failures reached redacted DLQ; offsets committed;
  consumer healthy; runtime bucket creation denied; 20-event ETL dataset
  published with verified digest, counts and job history.
- Docker shutdown: `python3 scripts/local_stack.py down` passed.
- Documentation links: 71 Markdown files checked; all relative links resolved.
- Secret scan: tracked-file high-signal scan found no AWS access keys, GitHub
  tokens, OpenAI-style API keys or private key blocks.
- Ignored local secret/state check: no `.local`, `.env`, `.tfvars`, `.tfstate`,
  `.pem` or `.key` paths are tracked.
- Git remote check: `origin` points to
  `https://github.com/Shaikdavudh11/nielsen-datapulse-ai.git`, and
  `git ls-remote origin HEAD` resolved to
  `f5b72e8f81929db8970b2499a3cbdad4bc757eea`.
- Git publication state: local `main` is ahead of `origin/main` by two commits
  before this documentation commit. Release publication remains pending explicit
  push/release approval.

No GitHub release was created during this pass because release publication
requires pushing the local validation commits and explicit approval.
