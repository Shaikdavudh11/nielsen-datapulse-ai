# Technology stack

Status: staged project design. This document does not install dependencies or
assert that Nielsen uses our selected stack. The source categories and narrow
job-description signals are in the
[product evidence register](../requirements/PRODUCT_REQUIREMENTS.md).

The application foundation implements the scope described in
[application foundation feature](../features/003-application-foundation.md). Backend dependencies are
locked in `apps/backend/uv.lock`; frontend dependencies in
`apps/frontend/package-lock.json`. Only the frontend, backend, configuration,
health contract, and local test tooling are installed. Other introduction gates
below remain plans.

The synthetic streaming infrastructure selects Redpanda for local Kafka-compatible transport, confluent-kafka
for protocol clients and MinIO for local processed objects. The official archived
MinIO source is compiled at a pinned revision; no maintained production distribution
is claimed. Docker image digests, source revision and the one Python lockfile are
tracked. Hosted deployment remains deferred. See
[synthetic streaming infrastructure feature](../features/005-synthetic-data-infrastructure.md).

## Selection rules

The master brief mandates Next.js, a primary FastAPI backend, and one PostgreSQL
database within a modular monolith. Other proposed tools enter only when a feature
needs them. Keep dependency management centralised within each language workspace:
one frontend manifest/lockfile and one backend manifest/lockfile, with shared runtime
configuration validation. Do not create a manifest per business module.

Select supported, mutually compatible versions in the implementation specification,
pin resolved dependencies/container images, record licenses, and test upgrades.
No version in this planning document should be interpreted as “latest” or as an
untested compatibility guarantee. Repository licensing is still pending owner
approval; this phase does not add `LICENSE`.

## Technology decisions and introduction gates

| Area | Technology and status | Purpose / justification | First introduction |
| --- | --- | --- | --- |
| Frontend | Next.js, React, TypeScript — selected by brief | One operator UI and typed API consumption; rendering/routing only, business authority stays in backend. | P2 shell; P3 feature screens |
| UI styling | Tailwind CSS, shadcn/ui — implemented for the application shell | Responsive application shell and accessible primitives. Vendored shadcn MIT notice is retained; project licensing is still pending. | P2 application foundation |
| Backend | Python, FastAPI — selected by brief | One typed HTTP API with internal routers/use cases and generated OpenAPI. | P2 |
| Contracts | Pydantic — selected baseline | Central settings and validated API/event DTOs; model validation does not replace authorisation. | P2 |
| Persistence | PostgreSQL, SQLAlchemy, Alembic — selected baseline | One relational authority, transaction/unit-of-work abstractions, coordinated migrations. | P2 |
| Durable background work | PostgreSQL job/outbox tables and backend runner — selected design | Avoid adding Redis/Celery or a second business application; transactionally record work. | P4 |
| Streaming | Redpanda — implemented locally; standard Kafka client | Synthetic audience delivery, consumer lag, replay and DLQ exercises. Apache Kafka broker verification is deferred. | Synthetic streaming infrastructure advances this portion of P8 |
| Artifact storage | MinIO — implemented locally from pinned official source | Private processed JSON objects, limited runtime credentials; archived upstream and AGPL license documented. | Synthetic streaming infrastructure advances this portion of P8 |
| Local infrastructure | Docker, Docker Compose — selected baseline | Reproducible dependencies and optional infrastructure profiles. | P2, profiles added with features |
| Telemetry | OpenTelemetry — selected baseline | Correlation and instrumentation in application/worker; no dedicated tracing database required initially. | P4 |
| Metrics and views | Prometheus, Grafana — proposed | Scrape bounded operational metrics and inspect health/rule behaviour. | P5 |
| Logs | Loki — proposed | Centralised access-controlled logs when local structured logs no longer suffice for the scenario. | P5 |
| AI | Provider-neutral LLM adapter and typed tool calling — selected design; provider deferred | Structured evidence-backed assistance with strict budgets and deterministic fallback. | P6 |
| Tool protocol | MCP — optional/deferred | Only if a defined external tool integration requires it; same permissions, budgets, and evidence rules as direct tools. | After a specific feature spec |
| AI orchestration | Deterministic Python workflow — selected baseline | Explicit state, tool scope, and auditability without an agent framework or extra deployable service. | P6 |
| CI | GitHub Actions — implemented for PR validation | Reproducible lint, type, unit, dependency, container, security and deployment validation before merge. | P2 onward |
| Testing | pytest, Vitest/Testing Library, Playwright/axe — implemented foundation tooling | Python configuration/API/boundary tests, frontend unit/component tests, and real desktop/mobile browser integration. | P2 onward |
| Deployment exercise | Kubernetes — deferred | Demonstrate resource limits, probes, network controls, and coordinated deployment after local reliability works. | P9 |
| Cloud / IaC | AWS, Terraform — blueprint implemented, apply deferred | Reviewed, cost-bounded, reproducible deployment of the same application. | P9, only with explicit infrastructure approval |

Prometheus/Loki/object storage maintain their own infrastructure data; they do not
become additional application databases. No vector database, graph database,
service mesh, API gateway product, workflow engine, or distributed business bus is
required by this baseline. Additions require a concrete feature need and decision.

## Integration contracts

- Database access uses the application unit of work and module repositories.
- API consumers use the versioned OpenAPI contract and explicit pagination/errors.
- Provider, broker, object-store, and infrastructure adapters implement typed ports
  with timeout, retry, redaction, and idempotency semantics documented per adapter.
- LLM provider/model, token accounting, pricing ceiling, data handling, and fallback
  must be fixed before live provider calls. Tests default to deterministic fakes.
- Observability exporters must preserve context and avoid credentials/payloads;
  exporter outages cannot be silently interpreted as workload recovery.
- Dependency versions and service endpoints are configuration, not hard-coded into
  business modules. Credentials are never committed or passed to the browser/model.

## What the public research does and does not justify

J-01 provides a reason to explore cloud operations, infrastructure as code, and
observability skills. It does not mandate our framework, database, CI provider,
broker distribution, or deployment shape. Those remain project decisions under
A-03. The project does not claim a match to Nielsen's production technology
inventory. No proprietary architecture is inferred from a job requirement.

## Before adding a dependency

Record the feature/requirement it supports, supported version and license,
alternatives considered, configuration/credential needs, resource cost, failure
behaviour, security implications, and verification command. The
[roadmap](../DEVELOPMENT_ROADMAP.md) lists the phase gates and unresolved choices.
Dependencies and cloud resources must not be installed or provisioned merely to
complete this specification phase.
