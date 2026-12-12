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

Project foundation and engineering specifications only. This repository contains
engineering instructions, the initial directory layout, and a documented product,
architecture, security model, and development roadmap. Application code,
dependencies, infrastructure configurations, and CI workflows will be introduced
only when required by subsequent specifications.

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

These are proposed technologies, not installed dependencies or implemented
capabilities.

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

Empty directories are tracked with `.gitkeep` placeholders. Backend module
boundaries are specified; their package structure and implementation follow in
later feature specifications.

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

These are project specifications, not implemented capabilities or Nielsen
production architecture. Numeric targets are proposed and have not been measured.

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

There is no application setup or runtime test command yet. Foundation verification
covers the directory layout, Git ignore rules, reviewed file contents, and local
and remote Git state. Never report tests or performance results that were not run
or measured.

## License

A license decision is pending owner approval. No `LICENSE` file has been added.
