# System architecture

Status: baseline design for this portfolio project, not an implemented system or
a description of Nielsen infrastructure. Evidence classification is defined in
[PRODUCT_REQUIREMENTS.md](../requirements/PRODUCT_REQUIREMENTS.md).

## Architecture decision register

All baseline architectural decisions are recorded here or in the linked owning
document before implementation. A deferred choice is a gate for its phase, not
permission to select it silently while coding.

| ID | Decision | Owner / rationale |
| --- | --- | --- |
| D-01 | Modular monolith, one repository and coordinated application release | [ADR-0001](../../docs/decisions/ADR-0001-modular-monolith.md); simpler transactions and operation for this scope. |
| D-02 | One Next.js frontend and one primary FastAPI backend; backend owns business rules | [MODULAR_MONOLITH.md](MODULAR_MONOLITH.md); avoid a second business backend in Next.js. |
| D-03 | One PostgreSQL database per environment; logical ownership by module; one migration history | Database strategy below. |
| D-04 | Direct typed module calls and PostgreSQL durable jobs/outbox; no internal business message bus | [MODULAR_MONOLITH.md](MODULAR_MONOLITH.md); reliable work without extra services. |
| D-05 | Synthetic batch pipeline first; streaming and object storage introduced only with their scenario | [DATA_FLOW.md](DATA_FLOW.md); avoid premature infrastructure. |
| D-06 | Deterministic rules and impact traversal are authoritative; LLM outputs are advisory | [FUNCTIONAL_REQUIREMENTS.md](../requirements/FUNCTIONAL_REQUIREMENTS.md). |
| D-07 | Immutable proposals, explicit approval, constrained execution, independent verification | [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md). |
| D-08 | Single organisation/environment deployment with scoped RBAC and external identity for hosted use | [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md); no multi-tenant claims. |
| D-09 | Docker Compose for local use; Kubernetes and AWS/Terraform only after operational gates | Infrastructure strategy below. |
| D-10 | OpenTelemetry instrumentation, structured logs, later Prometheus/Grafana/Loki | [TECH_STACK.md](TECH_STACK.md); bounded and access-controlled telemetry. |
| D-11 | Shared API/event contracts and minimal shared domain primitives; module-owned persistence models | [MODULAR_MONOLITH.md](MODULAR_MONOLITH.md); prevent accidental cross-module coupling. |
| D-12 | Secrets via environment/managed injection, synthetic data, versioned tests and restore evidence | [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md) and [NFRs](../requirements/NON_FUNCTIONAL_REQUIREMENTS.md). |
| D-13 | Dedicated staged local Kubernetes, bounded Prometheus metrics, native OTLP logs and Grafana dashboards | [ADR-0003](../../docs/decisions/ADR-0003-local-kubernetes-observability.md); resource-aware deployment and explicit telemetry gaps. |
| D-14 | Telemetry-owned deterministic rules; incident correlation with immutable evidence and atomic audit; detector cannot resolve incidents | [Data reliability feature](../features/008-data-reliability.md); explicit unknown states and preservation of the verification gate. |
| D-15 | Evidence-grounded in-process orchestration; fixed tools and server-rendered facts; optional model prioritization | [AI investigation feature](../features/009-ai-investigation.md); no model-authored infrastructure claims, no separate agent services, no unnecessary MCP server. |
| D-16 | Immutable catalog DAG snapshots; bounded temporal evidence; deterministic hypothesis ranking and incidents-owned impact traversal | [Root cause and downstream impact feature](../features/010-root-cause-impact.md); existing investigation store, no graph database or agent service, historical coverage gaps explicit, no causal-proof claims. |

## Logical system view

```mermaid
flowchart TB
    U[Operator / approver / viewer] --> F[One Next.js frontend]
    F --> B[One primary FastAPI application]
    B --> M[Internal domain modules and application workflows]
    M --> P[(One PostgreSQL database)]
    W[Optional worker: same backend image and modules] --> M
    S[Synthetic demo pipeline in backend codebase] --> M
    X[Later allowlisted pipeline / infrastructure adapters] --> M
    M --> L[Optional external LLM API: redacted evidence]
    M --> K[Later Kafka or Redpanda: demo pipeline transport]
    M --> O[Later MinIO: synthetic artifacts and evidence]
    B --> T[Logs / metrics / traces]
    W --> T
    T --> V[Supporting observability infrastructure]
```

The diagram shows dependencies, not separate business services. The worker and
synthetic runner are execution modes of the same backend release. Supporting
datastores and telemetry components are infrastructure. Only the frontend/API
entry point is exposed to users; data stores and administration endpoints remain
private. Target infrastructure credentials never reach the browser or model.

## Request and background execution

The browser uses a versioned backend API. Next.js may render views and proxy
requests for same-origin access, but it does not own incident, approval, or database
logic. FastAPI composes routers, authorisation, workflows, module interfaces, and
adapters. Long investigations and actions return job identifiers promptly.

PostgreSQL stores pending work in the same transaction as the triggering command
and audit record. A bounded runner claims jobs with leases and locks, records
attempts, and invokes the same application workflows. Start with one runner; when
blocking or long work warrants a separate process, use the same image, configuration
schema, migrations, and release version. Never create a separately developed
worker service. Concurrency controls remain necessary even with one runner because
process restarts and duplicate requests can overlap.

## Database strategy

PostgreSQL is authoritative for catalogues, dependencies, run/stage state,
normalised observations, incident history, evidence metadata, investigations,
proposals, approvals, execution attempts, verification records, audit events,
and system jobs/outbox entries. Use one application database per deployment and
one coordinated Alembic migration chain. Tests use an isolated disposable database
with the same engine, not a substitute SQL engine.

Start with one SQL schema and module-prefixed tables; these are ownership
boundaries, not separate databases. Use foreign keys for stable referenced IDs,
unique constraints for source/event identity and command idempotency, UTC timestamp
columns, explicit state constraints, and indexed foreign keys/time-range lookups.
Use JSONB only for bounded versioned payloads, not as a replacement for relational
approval and execution invariants. Full telemetry time series live in the monitoring
store; persist only workflow-relevant observations and evidence in PostgreSQL.

Modules write only their own tables through their interfaces. Application workflows
may share a unit of work across module calls to commit related changes atomically;
they never bypass ownership with direct SQL. A transaction ends before any external
network call. Cross-module reads use DTOs or explicitly owned read projections;
avoid an uncontrolled global ORM model graph.

Use optimistic record versions for edits, and short row locks/unique constraints
for job claims, incident fingerprint creation, and approval consumption. PostgreSQL
provides row locks for concurrent access; the application must still define its
state transitions and retry policy. [PostgreSQL locking documentation](https://www.postgresql.org/docs/current/explicit-locking.html)

Store object digests, size, redaction version, location reference, and availability
in PostgreSQL when object storage arrives. Objects are not a second transactional
database. No distributed transaction with an object store, broker, or cloud API is
assumed. Retention and compensation/reconciliation are explicit in
[DATA_FLOW.md](DATA_FLOW.md).

Separate runtime, migration, backup, and maintenance credentials. The normal runtime
cannot perform DDL or rewrite audit history. Backups, restore drills, and retained
evidence follow NFR-06. After restoring state, dispatch stays disabled and prior
approvals become invalid until reconciliation and fresh human approval.

## Infrastructure strategy

| Stage | Topology and operating rules |
| --- | --- |
| Local application foundation | Frontend and backend processes plus PostgreSQL; Docker Compose provides reproducible dependencies. Bind development ports to loopback. No cloud account required. |
| Local reliability demonstration | Same applications, optional same-image worker, and opt-in Compose profiles for broker, MinIO, Prometheus, Grafana, and Loki as their specifications land. Named volumes contain synthetic data only. |
| Kubernetes exercise | Frontend/backend workloads and, if needed, same-image worker; readiness, resource limits, non-root containers, secrets injection, private data services, and restricted network policy. One business backend release regardless of pod count. |
| AWS demonstration | A later reviewed Terraform plan defines one region, private data subnets, controlled ingress/TLS, scoped IAM, encrypted storage, database backups, and budget limits. Prefer managed PostgreSQL for the database role; no additional business database. Exact compute/database services, sizing, and region are gated decisions, not invented existing infrastructure. |

Kubernetes is a learning/deployment target, not a prerequisite for product logic.
Do not provision EKS, MSK, a NAT gateway, or any other paid resource merely because
a public job description mentioned it. Cloud topology, cost estimate, secret
management, rollback, and approval are required before a deploy/apply operation.

Application replicas may scale together without changing module boundaries.
PostgreSQL remains a shared dependency and potential bottleneck/failure domain;
no high-availability or zero-downtime claim is made by this design. Expand/contract
migrations and release compatibility must be tested before rolling deployments.

## Operational and failure boundaries

Provider failure leaves rule-based monitoring and evidence retrieval available.
Broker/object-store failure degrades the affected demonstration and evidence
coverage. Database failure blocks commands, ingestion acknowledgements, and
dispatch. A worker crash can resume read-only work from a lease; mutations with an
ambiguous external result require reconciliation. Monitoring-system failure must
show loss of visibility rather than falsely green pipeline status.

Health endpoints, bounded queues, timeouts, circuit breaking for repeated provider
failures, metrics, and runbooks are specified in the [NFRs](../requirements/NON_FUNCTIONAL_REQUIREMENTS.md).
The backend is a shared failure domain; resource budgets and testing contain this
risk but do not create microservice-style process isolation.

## Implementation gate

This architecture set is the planning baseline. Before each feature, record its
API/event schemas, migrations, affected decisions, threat cases, and acceptance
tests in a feature specification. Resolve the phase's open choices in
[DEVELOPMENT_ROADMAP.md](../DEVELOPMENT_ROADMAP.md) before adding dependencies or
deploying. No application implementation is included in the specification baseline.
