# Nielsen DataPulse AI

An independent engineering portfolio project for an AI-powered DataOps platform
focused on cloud infrastructure and data pipeline reliability.

The planned platform will monitor distributed data pipelines, detect failures,
investigate root causes, analyse downstream impact, recommend or execute approved
remediation actions, and verify recovery using evidence.

This project is inspired by publicly available Nielsen business information and
technology requirements. It is not affiliated with, endorsed by, or adopted by
Nielsen, and it has no access to Nielsen's private infrastructure.

## Current status

The application foundation is implemented: a responsive Next.js workspace and
one FastAPI backend with validated configuration, structured logs, versioned
health endpoints, and a live connection monitor. Automated tests cover both
applications and their browser integration.

The database foundation adds PostgreSQL connection management, Alembic migrations,
an independent database probe, and internal append-only audit persistence. See the
[domain map](specs/architecture/DOMAIN_MODULES.md) and
[database verification](docs/testing/DATABASE_FOUNDATION.md).

Synthetic streaming is implemented with Redpanda, PostgreSQL receipts, MinIO
processed objects, retries, a redacted DLQ, and consumer monitoring. Use the
[streaming infrastructure guide](docs/development/STREAMING_INFRASTRUCTURE.md)
for Compose startup, generation, verification, and safe shutdown.

Deterministic ETL adds validated manifests, UTC aggregates, fictional enrichment,
completeness checks, durable job states/history and bounded retries. Datasets are
published to MinIO after successful processing. See the
[ETL operator guide](docs/development/ETL_PROCESSING.md) for the end-to-end demo
and explicit submit/run/show commands.

A dedicated local Kubernetes deployment now includes Prometheus, Grafana, Loki and
OpenTelemetry. Its reliability dashboard covers resource use, requests, consumer
lag, throughput and ETL failures, with verified synthetic failure detection and
recovery. Use the [staged Kubernetes guide](docs/development/LOCAL_KUBERNETES.md)
and [verification evidence](docs/testing/KUBERNETES_OBSERVABILITY.md).

Deterministic reliability intelligence now detects lag, freshness, ETL failures,
schema drift, duplicates, missing records, low throughput and incomplete datasets.
Configurable rules generate correlated incidents with immutable evidence and atomic
audit; healthy measurements do not bypass recovery verification. See the
[reliability operator guide](docs/development/DATA_RELIABILITY.md) and
[test evidence](docs/testing/DATA_RELIABILITY.md).

Evidence-based investigation adds a bounded DataOps Orchestrator with pipeline,
Kafka, ETL and Kubernetes capabilities, controlled tools, cited findings and durable
history. It works offline and supports optional model assistance without allowing
model-authored facts or infrastructure mutations. See the
[investigation operator guide](docs/development/AI_INVESTIGATION.md) and
[verification report](docs/testing/AI_INVESTIGATION.md).

Temporal root cause analysis now correlates metrics, logs, Kubernetes events,
Kafka status, ETL and deployment history against a versioned dependency graph.
Reports distinguish recorded evidence, ranked hypotheses and potential downstream
impact. See the [RCA operator guide](docs/development/ROOT_CAUSE_ANALYSIS.md),
[three synthetic scenarios and test results](docs/testing/ROOT_CAUSE_ANALYSIS.md).

The dashboard health indicator still describes the application process only.
Pipeline registration, hosted identity, investigation UI, recovery verification,
remediation and CI remain later work. No real Nielsen data or fabricated dashboard metrics are used.

See [local development](docs/development/LOCAL_DEVELOPMENT.md) for installation,
configuration, startup, generated API contracts, and test commands. The application foundation scope
and decisions are in the
[application foundation specification](specs/features/003-application-foundation.md).

## Architecture

The project will use a **modular monolith**:

- One Next.js frontend application.
- One primary FastAPI backend application.
- One PostgreSQL database.
- Internally separated business modules with well-defined interfaces.
- Shared schemas and domain models, with centralised configuration and dependency
  management.
- Background processing in the same backend codebase, reusing its domain modules
  if a separate process is necessary.

There will be no independently deployed business microservices. Kafka or Redpanda,
MinIO, Prometheus, Grafana, and Loki are potential supporting infrastructure
dependencies and will be added only as needed.

## Proposed technology stack

| Area | Technologies under consideration |
| --- | --- |
| Frontend | Next.js, React, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, Alembic |
| Data | PostgreSQL, Apache Kafka or Redpanda, MinIO |
| Infrastructure | Docker, Docker Compose, Kubernetes, Terraform, AWS |
| Observability | Prometheus, Grafana, Loki, OpenTelemetry |
| AI | LLM APIs, tool calling, MCP, evidence-based agent orchestration |
| CI/CD | GitHub Actions |

Next.js, React, TypeScript, Tailwind CSS, shadcn/ui, Python, FastAPI, Pydantic,
SQLAlchemy, Alembic, PostgreSQL, Redpanda, MinIO, Docker, Compose, Kubernetes,
Prometheus, Grafana, Loki and OpenTelemetry are implemented
for the current foundation. Remaining technologies are staged proposals;
their presence in this table does not imply implementation.

## Repository layout

```text
nielsen-datapulse-ai/
├── apps/
│   ├── frontend/
│   └── backend/
├── infrastructure/
│   ├── docker/
│   ├── kubernetes/
│   ├── terraform/
│   └── monitoring/
├── specs/
│   ├── requirements/
│   ├── architecture/
│   └── features/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── e2e/
│   └── failure-scenarios/
├── docs/
│   ├── architecture/
│   ├── decisions/
│   ├── development/
│   ├── operations/
│   ├── testing/
│   └── research/
├── scripts/
├── .github/
│   └── workflows/
├── .gitignore
├── AGENTS.md
└── README.md
```

Unimplemented directories retain `.gitkeep` placeholders. The backend package at
`apps/backend/src/datapulse` separates core configuration, versioned API routing,
and the health module. Business modules follow later feature specifications.

## Engineering specifications

| Document | Scope |
| --- | --- |
| [Product requirements](specs/requirements/PRODUCT_REQUIREMENTS.md) | Purpose, users, scope, source evidence, and explicit assumptions |
| [Functional requirements](specs/requirements/FUNCTIONAL_REQUIREMENTS.md) | Capabilities, acceptance cases, state rules, AI responsibilities, failure scenarios |
| [Non-functional requirements](specs/requirements/NON_FUNCTIONAL_REQUIREMENTS.md) | Proposed quality targets, observability, retention, and testing strategy |
| [System architecture](specs/architecture/SYSTEM_ARCHITECTURE.md) | Decision register, database strategy, runtime and infrastructure design |
| [Modular monolith](specs/architecture/MODULAR_MONOLITH.md) | Module ownership, interfaces, dependency rules, and transactions |
| [Data flow](specs/architecture/DATA_FLOW.md) | Synthetic pipeline, ingestion, investigation, approval, execution, and recovery |
| [Technology stack](specs/architecture/TECH_STACK.md) | Selected/proposed technologies and introduction gates |
| [Security architecture](specs/architecture/SECURITY_ARCHITECTURE.md) | Trust boundaries, access, secrets, AI tools, and remediation controls |
| [Development roadmap](specs/DEVELOPMENT_ROADMAP.md) | Dependencies, phase order, unresolved choices, and exit criteria |
| [ADR-0001](docs/decisions/ADR-0001-modular-monolith.md) | Modular monolith rationale, alternatives, consequences, and enforcement |

These describe project decisions and planned capabilities, not Nielsen production
architecture. Numeric targets are proposed and have not been measured. Implemented
scope is recorded in feature specifications.

## Development workflow

Read [AGENTS.md](AGENTS.md) and the applicable specification before making changes.
The initial scope is defined in the
[project foundation specification](specs/requirements/001-project-foundation.md).

1. Inspect existing code and instructions; identify dependencies and prepare a plan.
2. Implement one specified feature with automated tests for important capabilities.
3. Run relevant checks, inspect the changes, and update documentation.
4. Create a focused local Conventional Commit and report its hash, detailed changes,
   and verification results. Push only when explicitly requested by the user.

Keep secrets, credentials, and environment files out of Git. Use environment
variables for configuration, apply least privilege, and require approval for
potentially disruptive infrastructure actions. Remediation must be approval
controlled, and AI investigations must be supported by evidence.

Start the backend from `apps/backend` with `uv sync --frozen`, then
`uv run uvicorn datapulse.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log`.
In a second terminal, run `npm ci` and `npm run dev` from `apps/frontend`, then open
[the workspace](http://127.0.0.1:3000). The defaults connect these two processes.
The [development guide](docs/development/LOCAL_DEVELOPMENT.md) documents the full
test suite and production build. Never report tests or performance results that
were not run or measured.

## License

A license decision is pending owner approval. No `LICENSE` file has been added.
