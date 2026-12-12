# ADR-0001: Use a modular monolith

Date: 2026-12-12.
Status: accepted architecture constraint from the project owner's master brief.
Implementation status: specification only.
Decision owner: project maintainer.

## Context

Nielsen DataPulse AI is an independent portfolio platform for pipeline reliability:
monitoring, detection, evidence-backed investigation, downstream impact, approved
remediation, and recovery verification. There is one public repository and a small
initial delivery/operations scope. Incident, approval, and execution invariants
benefit from a coherent transactional model.

The master instructions explicitly require a modular monolith and prohibit
independently deployed business microservices. Public Nielsen business research
and job-description signals provide context, not a private architecture blueprint.
This decision makes no claim about how Nielsen deploys its systems.

## Decision drivers

- Preserve approval and audit consistency across related workflows.
- Keep development, testing, dependency upgrades, and local reproduction practical.
- Separate business responsibilities without adding network/deployment boundaries.
- Limit infrastructure and operational burden until a feature needs it.
- Support synthetic failure/recovery exercises with observable and explainable state.
- Respect the owner's mandatory architecture and evidence-based claims.

## Decision

Build one Next.js frontend, one primary FastAPI backend, and one PostgreSQL
application database per environment in one repository. The backend consists of
internally separated modules with typed interfaces, owned persistence, shared
boundary schemas/domain primitives, central configuration/dependency management,
and one migration history. Use direct in-process module calls and database
transactions for related state changes.

Durable background work remains in the same backend codebase. An optional worker
uses the same image, domain modules, dependency lockfile, migrations, and release
version. It is an execution mode of the application, not an independently developed
or deployed business product. Kafka/Redpanda, MinIO, Prometheus, Grafana, and Loki
are optional supporting infrastructure introduced with their feature gates.

Next.js owns presentation and may proxy same-origin requests; the FastAPI backend
owns authorisation and business decisions. Do not put a second domain backend in
Next.js handlers or make internal modules communicate through HTTP/Kafka.

## Alternatives considered

| Alternative | Benefits | Reasons not selected |
| --- | --- | --- |
| Business microservices with separate stores/releases | Independent scaling, deployment, and process isolation | Prohibited by the brief; introduces distributed consistency, service identity, API versioning, retries and more deployment/observability work without demonstrated need. |
| Unstructured single backend | Minimal initial organisation | Weak ownership and uncontrolled coupling make approval/audit invariants and testing harder as scope grows. |
| Modular monolith | Explicit boundaries with local calls, coordinated release and one transactional store | Selected; accepts shared process/database risks and requires deliberate boundary enforcement. |

The choice is about this project's constraints and scope. It does not assert that
microservices are unsuitable for other organisations or that a monolith is always
faster, cheaper, or more reliable. No comparative performance measurement exists.

## Consequences

Positive consequences: a simpler local environment; fewer network failure cases
between business modules; one coherent schema/migration history; shared transaction
and audit boundaries; and straightforward end-to-end tests across the workflow.

Costs and limitations: modules cannot deploy independently; one expensive workload
can affect others; the database and backend are shared failure domains; whole-app
scaling may overprovision some modules; and boundary discipline requires tests and
review. A shared database does not by itself guarantee correct business transactions.

Mitigations: module-owned repositories, typed public contracts, acyclic imports,
short transactions, bounded job concurrency, rate/size limits, timeouts, scoped
credentials, telemetry, and crash/replay/concurrency testing. Separate background
processes only when technically needed and keep them within the same application
release. No claim of process isolation between internal modules is made.

## Enforcement and verification

- Check module imports and ownership against [MODULAR_MONOLITH.md](../../specs/architecture/MODULAR_MONOLITH.md).
- Review deployment manifests for one business backend release and no per-module
  service/database/migration ownership.
- Test atomic domain/audit/job writes and safe replay; do not claim exactly-once
  external side effects.
- Keep one migration head and one dependency set per language workspace.
- Add only phase-required infrastructure, following [TECH_STACK.md](../../specs/architecture/TECH_STACK.md).

## Revisit conditions

Measured bottlenecks may justify indexes, query changes, bounded worker processes,
resource limits, or coordinated application replication within this architecture.
Do not pre-emptively design service extraction. Changing the mandatory architecture
requires a new explicit user requirement, documented evidence/tradeoffs, and a
superseding ADR before implementation.

Related specifications: [system architecture](../../specs/architecture/SYSTEM_ARCHITECTURE.md),
[data flow](../../specs/architecture/DATA_FLOW.md),
[security architecture](../../specs/architecture/SECURITY_ARCHITECTURE.md), and
[development roadmap](../../specs/DEVELOPMENT_ROADMAP.md).
