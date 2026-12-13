# Nielsen DataPulse AI

Nielsen DataPulse AI is a modular monolith DataOps platform for synthetic cloud
infrastructure and data pipeline reliability scenarios. It monitors a fictional
media event pipeline, records deterministic evidence, detects reliability failures,
investigates incidents, ranks root cause hypotheses, and explains downstream impact.

The project is an independent engineering implementation inspired by publicly
available Nielsen business context and technology signals. It is not affiliated
with, endorsed by, or adopted by Nielsen, and it does not use private Nielsen data
or infrastructure.

## What This Project Does

The implemented platform demonstrates the core reliability workflow:

1. Generate synthetic streaming audience events.
2. Ingest events through Redpanda-compatible Kafka.
3. Store processed artifacts in MinIO.
4. Track receipts, jobs, evidence, incidents, investigations, and dependency graphs
   in PostgreSQL.
5. Run deterministic ETL jobs with validation, retries, history, and dataset
   publication.
6. Detect data reliability failures such as lag, freshness, schema drift,
   duplicates, missing records, throughput drops, failed jobs, and incomplete
   datasets.
7. Investigate incidents using bounded application tools and cited evidence.
8. Correlate metrics, logs, Kubernetes events, Kafka status, ETL history,
   deployment context, and pipeline dependencies for root cause and impact analysis.
9. Recommend and execute policy-controlled synthetic remediation only after
   required permissions and approvals.
10. Verify recovery using health, lag, freshness, processing, completeness and
    downstream checks rather than API success alone.
11. Generate operational, data quality, recovery, failure evaluation and FinOps
    reports with simulation disclosure.
12. Expose a Next.js operator workspace and FastAPI backend health/API surface.
13. Provide local Docker Compose, staged Kubernetes observability exercises,
    Terraform validation and pull request automation.

All business capability is implemented inside one backend codebase. Redpanda,
MinIO, PostgreSQL, Prometheus, Grafana, Loki, Docker, and Kubernetes are supporting
infrastructure, not business microservices.

## Quick Start

For the complete local setup and runbook, use
[Local Setup And Run Guide](docs/development/LOCAL_SETUP_RUN.md).

The fastest way to run the application UI against the full local synthetic stack is:

```sh
python3 scripts/local_stack.py init
python3 scripts/local_stack.py build
python3 scripts/local_stack.py up
python3 scripts/local_stack.py verify
```

Then start the frontend in another terminal:

```sh
cd apps/frontend
npm ci
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:18000 npm run dev
```

Open `http://127.0.0.1:3000`.

Stop the Compose stack without deleting its persisted local data:

```sh
python3 scripts/local_stack.py down
```

## Architecture

The project uses a modular monolith architecture:

- One Git repository.
- One Next.js frontend application.
- One primary FastAPI backend application.
- One PostgreSQL database.
- Internal modules with explicit public contracts.
- Centralized configuration, logging, migrations, and dependency management.
- No independently deployed business microservices.

```mermaid
flowchart LR
    Operator[Operator Browser] --> Frontend[Next.js Frontend]
    Frontend --> API[FastAPI Modular Monolith]

    API --> Postgres[(PostgreSQL)]
    API --> Kafka[Redpanda / Kafka API]
    API --> MinIO[(MinIO Object Storage)]

    API --> Modules[Internal Domain Modules]
    Modules --> Telemetry[Telemetry and ETL]
    Modules --> Incidents[Incident Management]
    Modules --> Investigation[AI Investigation]
    Modules --> Catalog[Dependency Graph Catalog]

    Prometheus[Prometheus] --> API
    Grafana[Grafana] --> Prometheus
    Loki[Loki] --> API
```

## Reliability Flow

```mermaid
flowchart LR
    Source[Synthetic Source] --> Kafka[Kafka Topic]
    Kafka --> Consumer[Backend Consumer]
    Consumer --> ETL[ETL Job]
    ETL --> Dataset[Published Dataset]
    Dataset --> Downstream[Downstream Service]

    Consumer --> Evidence[Evidence Store]
    ETL --> Evidence
    Evidence --> Rules[Deterministic Reliability Rules]
    Rules --> Incident[Incident]
    Incident --> Investigation[Evidence-Based Investigation]
    Investigation --> RCA[Root Cause And Impact Report]
```

The dependency graph used for impact analysis is:

```text
Source -> Kafka -> Consumer -> ETL -> Dataset -> Downstream Service
```

Reports distinguish recorded evidence from hypotheses. The system does not claim
causal proof when evidence is incomplete.

## Implemented Capabilities

| Area | Status |
| --- | --- |
| Frontend workspace | Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, responsive shell, health monitor |
| Backend API | FastAPI, validated settings, structured JSON logs, versioned health endpoints, safe errors |
| Database | PostgreSQL, SQLAlchemy, Alembic migrations, append-only audit, module boundary checks |
| Streaming | Redpanda-compatible Kafka topics, producer, consumer, retries, DLQ, consumer health |
| Object storage | MinIO processed artifacts and published dataset outputs |
| ETL | Event validation, transformation, enrichment, completeness checks, durable jobs/history, retries |
| Reliability engine | Deterministic rules, threshold policy, evidence snapshots, correlated incidents |
| Investigation | Bounded DataOps Orchestrator, controlled tools, cited findings, optional model assistance |
| Root cause analysis | Versioned dependency graph, temporal correlation, ranked hypotheses, downstream impact |
| Safe remediation | Approval-gated action policies, execution history, audit trail, recovery checks |
| Reporting | Health, freshness, quality, incident, root cause, remediation, recovery and simulated FinOps reports |
| Failure evaluation | Fifteen repeatable synthetic failure/recovery simulations with reproducible reports |
| Observability | Local Prometheus, Grafana, Loki, OpenTelemetry, Kubernetes deployment exercise |
| Automation | Terraform AWS blueprint, GitHub Actions validation, dependency and container scans |

Deferred work includes hosted authentication/RBAC integration, full incident UI,
actual AWS deployment, live restore drills, production release publication and
production image signing. Simulation and validation results are labelled as such.

## Backend Module Map

```text
datapulse/
├── core/              configuration, database, logging, middleware, observability
├── api/               FastAPI composition, routers, dependencies, probes
├── adapters/          Kafka, object storage, bounded HTTP, Kubernetes, provider adapters
├── modules/
│   ├── audit/         append-only audit records
│   ├── catalog/       dependency graph versions
│   ├── health/        application health contracts
│   ├── incidents/     incident state, events, impact traversal
│   ├── investigation/ evidence-backed reports and root cause analysis
│   ├── remediation/   action policy, approval, execution and recovery verification
│   ├── reporting/     operational, recovery and FinOps report documents
│   ├── failure_testing/repeatable synthetic failure evaluation
│   ├── simulation/    synthetic audience and failure scenarios
│   └── telemetry/     ingestion receipts, ETL, reliability evidence and rules
└── workflows/         cross-module application workflows
```

Modules communicate through public contracts and services. Cross-module ORM access,
direct writes into another module's tables, and separate business services are
intentionally avoided.

## Operator Workspace Screenshots

Verified headless Chromium captures across desktop (`1440x1000`) and mobile (`390x844`) viewports rendered against the live FastAPI modular monolith:

| Workspace | View |
| --- | --- |
| Overview & Capabilities (`/`) | ![Overview desktop workspace](docs/assets/overview-desktop.png) |
| Closed-Loop Incident Workbench & RBAC (`/workbench`) | ![Incident workbench desktop](docs/assets/workbench-desktop.png) |
| Streaming, ETL & Deterministic Reliability (`/pipelines`) | ![Pipelines desktop](docs/assets/pipelines-desktop.png) |
| Interactive Topology, RCA & 5-Stage Triage (`/investigations`) | ![Investigations desktop](docs/assets/investigations-desktop.png) |
| Recovery Guardrails & Policy Matrix (`/recovery`) | ![Recovery desktop](docs/assets/recovery-desktop.png) |
| FinOps & Exportable Reports (`/reports`) | ![Reports desktop](docs/assets/reports-desktop.png) |
| Repeatable Failure Evaluations (`/evaluations`) | ![Evaluations desktop](docs/assets/evaluations-desktop.png) |
| Mobile Responsive Layout (`390x844`) | ![Overview mobile workspace](docs/assets/overview-mobile.png) |

## Repository Layout

```text
nielsen-datapulse-ai/
├── apps/
│   ├── frontend/              Next.js operator workspace
│   └── backend/               FastAPI modular monolith
├── infrastructure/
│   ├── docker/                Compose and application images
│   ├── kubernetes/            Local RBAC support manifests
│   └── monitoring/            Prometheus, Grafana, Loki configuration
├── specs/
│   ├── requirements/          Product, functional, non-functional requirements
│   ├── architecture/          System, data flow, security, stack, module design
│   └── features/              Feature-level specifications
├── docs/
│   ├── decisions/             Architecture decision records
│   ├── development/           Operator and developer runbooks
│   └── testing/               Verification evidence
├── scripts/                   Local Compose and Kubernetes orchestration helpers
└── tests/                     Backend, integration, infrastructure tests
```

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js, React, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Data | PostgreSQL, Redpanda/Kafka API, MinIO |
| Infrastructure | Docker, Docker Compose, kind Kubernetes |
| Observability | Prometheus, Grafana, Loki, OpenTelemetry |
| AI workflow | Evidence-based orchestration, tool calling, optional provider adapter |
| Testing | pytest, Ruff, mypy, Vitest, Testing Library, Playwright |

## Documentation

| Document | Purpose |
| --- | --- |
| [Local Setup And Run Guide](docs/development/LOCAL_SETUP_RUN.md) | Practical end-to-end local runbook |
| [Local Development](docs/development/LOCAL_DEVELOPMENT.md) | Backend/frontend development commands and checks |
| [Streaming Infrastructure](docs/development/STREAMING_INFRASTRUCTURE.md) | Compose-based Redpanda, PostgreSQL, MinIO workflow |
| [ETL Processing](docs/development/ETL_PROCESSING.md) | Dataset job operation and publication behavior |
| [Data Reliability](docs/development/DATA_RELIABILITY.md) | Reliability rules, incidents, and interpretation |
| [AI Investigation](docs/development/AI_INVESTIGATION.md) | Evidence-based investigation workflow |
| [Root Cause Analysis](docs/development/ROOT_CAUSE_ANALYSIS.md) | Temporal RCA and downstream impact workflow |
| [Safe Remediation](docs/development/SAFE_REMEDIATION.md) | Approval-gated remediation and recovery verification |
| [FinOps Reporting](docs/development/FINOPS_REPORTING.md) | Operational reporting and simulated cost intelligence |
| [Failure Testing](docs/development/FAILURE_TESTING.md) | Repeatable synthetic failure evaluation |
| [Security Hardening](docs/development/SECURITY_HARDENING.md) | Security controls and validation commands |
| [Local Kubernetes](docs/development/LOCAL_KUBERNETES.md) | Staged Kubernetes and observability exercise |
| [Terraform And CI/CD](docs/development/TERRAFORM_CICD.md) | AWS blueprint and PR validation |
| [Incident Workbench & RBAC](docs/development/INCIDENT_WORKBENCH.md) | Stateful closed-loop workbench and dual-actor separation |
| [Interactive Topology & Triage](docs/development/INTERACTIVE_TOPOLOGY.md) | Clickable blast-radius graph and 5-stage triage runner |
| [Live Telemetry & OpenTelemetry](docs/development/LIVE_TELEMETRY.md) | Bounded SSE stream, SVG trend charts, and trace inspector |
| [Bounded MCP Server & AI Safety](docs/development/MCP_AND_AI_SAFETY.md) | JSON-RPC 2.0 MCP tool server and prompt-injection red-team sandbox |
| [Final Project Report](docs/FINAL_PROJECT_REPORT.md) | Release-readiness report and known limitations |
| [System Architecture](specs/architecture/SYSTEM_ARCHITECTURE.md) | Architecture decisions and runtime design |
| [Modular Monolith ADR](docs/decisions/ADR-0001-modular-monolith.md) | Rationale for avoiding microservices |
| [Contributing](CONTRIBUTING.md) | Development workflow and validation expectations |
| [Security](SECURITY.md) | Supported security posture and vulnerability reporting |

## Validation Snapshot

The latest local release-readiness pass is recorded in
[Final Project Report](docs/FINAL_PROJECT_REPORT.md). Local validation includes
backend lint/type/tests, frontend formatting/lint/type/tests/build, Terraform
validation, Docker Compose configuration validation, documentation link checks and
tracked-file secret scans. A GitHub release has not been published from this
workspace because local commits are ahead of `origin/main` and pushing/releasing
requires explicit approval.

## Development Rules

Before changing code, read [AGENTS.md](AGENTS.md) and the relevant specification.
Every meaningful change should be implemented with tests, verified honestly, and
committed locally using Conventional Commits. Do not push unless explicitly asked.

Do not commit secrets, `.env` files, generated local credentials, or infrastructure
state. Local credentials are generated under ignored `.local/` files.

## License

A license decision is pending owner approval. No `LICENSE` file has been added.
