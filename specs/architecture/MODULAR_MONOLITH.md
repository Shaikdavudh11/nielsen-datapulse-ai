# Modular monolith

Status: baseline design. Implements decisions D-01, D-02, D-04, and D-11 from
[SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md); no module directories are created
in this documentation phase.

## Why this architecture

The project has a small delivery scope and closely related workflows: an incident,
its evidence, an approval, and an execution attempt often need consistent state
changes. One backend release and one database keep transaction boundaries clear,
make local reproduction practical, and avoid managing service-to-service auth,
distributed contracts, network retries between business modules, and per-service
deployment pipelines before there is a demonstrated need.

Microservices could provide independent deployment, scaling, and process isolation,
but those benefits do not justify the added coordination for this portfolio scope.
We explicitly accept a shared process/database failure domain and coordinated
releases. This is a project decision, not a judgment about Nielsen's architecture.
The full alternatives and consequences are recorded in
[ADR-0001](../../docs/decisions/ADR-0001-modular-monolith.md).

## Module ownership and public interfaces

Names and records below are design contracts, not a final SQL schema. Interfaces
are typed Python operations invoked in process; they are not internal HTTP APIs.

| Module | Owned responsibility / records | Representative public interface | Must not own |
| --- | --- | --- | --- |
| `identity` | Principals, role grants, resource scopes, session metadata | `authorise`, `resolve_principal`, `manage_grant` | Incident policy, cloud credentials in model context. |
| `catalog` | Pipelines, stages, datasets, dependency edges, policy references and graph versions | `register_pipeline`, `get_graph_snapshot`, `update_policy` | Runtime health or infrastructure mutation. |
| `telemetry` | Runs, stage attempts, observations, quality results, evidence metadata, ingestion deduplication | `ingest`, `get_run`, `query_evidence`, `evaluate_health` | Incident lifecycle or approvals. |
| `incidents` | Incident episodes, fingerprints, severity, timeline, saved impact results | `open_or_correlate`, `transition`, `compute_impact` | LLM provider calls or direct execution. |
| `investigation` | Investigation runs, manifests, structured reports, provider usage | `investigate`, `get_report` | Approving proposals or writing incident/telemetry tables. |
| `remediation` | Action catalogue, versioned proposals, approval decisions, execution attempts | `propose`, `decide`, `claim_execution`, `record_outcome` | Marking recovery successful based on exit status. |
| `verification` | Verification plans, evaluations, evidence references and results | `evaluate_recovery`, `get_result` | Approving actions or closing incidents directly. |
| `audit` | Append-only security/domain audit events and authorised queries | `append_event`, `query_timeline` | Business decision logic or mutable copies of all domain records. |
| `simulation` | Synthetic fixture definitions, scenario runs, bounded fault controls | `run_scenario`, `apply_demo_action` | Real production data, arbitrary jobs, or unrestricted infrastructure access. |

Application `workflows` compose these interfaces. For example, the recovery workflow
asks `verification` for a result and then calls `incidents.transition`; verification
does not reach into incident persistence. The execution workflow invokes a typed
executor adapter after `remediation.claim_execution`; it records results through
the remediation interface. Identity checks remain in each externally callable use
case, including worker entry points.

## Dependency direction

All modules may depend on the minimal shared contracts and platform abstractions.
`audit` depends only on those foundations, not on identity or business modules.
The additional allowed module dependencies are:

| Module | Other modules it may call through public interfaces |
| --- | --- |
| `identity` | `audit` |
| `catalog` | `identity`, `audit` |
| `telemetry` | `catalog`, `identity`, `audit` |
| `incidents` | `catalog`, `telemetry`, `identity`, `audit` |
| `investigation` | `incidents`, `catalog`, `telemetry`, `identity`, `audit` |
| `remediation` | `investigation`, `incidents`, `catalog`, `identity`, `audit` |
| `verification` | `catalog`, `telemetry`, `identity`, `audit` |
| `simulation` | `catalog`, `telemetry`, `identity`, `audit` |

The dependency graph must remain acyclic. `workflows` sits above the modules and
may call several; modules never import it. Concrete executor/provider adapters
are wired at the application composition root. For example, a simulation executor
implements the remediation port without making remediation import simulation.
Routers call use cases; repositories do not call routers or other repositories.

## Intended backend shape

The future `apps/backend` contains one application package, a composition root,
module packages, shared contracts/domain primitives, platform adapters, and one
migration directory. Each substantial module separates public contracts/use cases,
domain rules, and persistence/integration details. Do not generate empty layers
for features that do not exist yet; the next implementation specification selects
the concrete package structure.

FastAPI routers can organise one application across files without creating separate
deployments. [FastAPI application structure documentation](https://fastapi.tiangolo.com/tutorial/bigger-applications/)

Shared domain primitives include IDs, actor context, UTC time ranges, severity,
evidence references, and typed errors. API/event DTOs have a single authoritative
schema. Python persistence models stay within the owning module. A shared contract
does not permit another module to mutate an ORM entity. Frontend types are derived
from the OpenAPI contract when introduced; a second handwritten domain model must
not drift from backend validation.

## Transactions and durable work

- The application unit of work owns commit/rollback. Called modules participate
  in that transaction and must not independently commit part of a workflow.
- Persist required audit metadata and durable jobs/outbox entries with the state
  they describe. Audit failure aborts a mutation that requires an audit record.
- Do not call a broker, object store, provider, or cloud API while holding a
  database transaction/row lock. Record intent, commit, call externally, then
  record the result in a new transaction.
- Use a PostgreSQL-backed job runner with job type, payload schema version,
  deduplication key, state, attempt count, availability time, lease owner/expiry,
  and a monotonic claim token. Only the current claim may complete a job.
- Idempotent reads/computations may retry after lease expiry within a budget.
  External mutations require an executor idempotency contract or reconciliation;
  a database lease alone cannot prevent a delayed external side effect.
- Domain notifications are in-process calls or durable outbox work dispatched to
  application handlers. Kafka is reserved for the demo pipeline/adapter boundary,
  not communication between internal business modules.

## API and deployment boundaries

One public backend API surface exposes module functionality. UI visibility does
not enforce authorisation; use cases do. The worker invokes the same authorised
use cases with a system actor constrained to a stored job scope. Never substitute
“worker” for an unrestricted administrator.

Frontend and backend are distinct runtimes but form one product release. An optional
worker reuses the backend image and dependency lockfile; it has no separate product
API, migration ownership, database, or independent version. Configuration is
validated centrally with explicit defaults and secrets supplied externally.

## Boundary enforcement and change policy

At P2 introduce automated checks rejecting forbidden imports, cycles, cross-module
ORM/repository access, and multiple migration heads. Add integration tests for
multi-module transaction rollback and contract compatibility as features arrive.
Review deployment manifests for separately versioned business components.

A new module needs a distinct responsibility, ownership table, interface, dependency
direction, and tests. Do not split packages into network services to solve an import
problem. Revisit performance using measurements, indexes, bounded workers, or whole
application scaling. A change to the mandatory architecture requires an explicit
new user requirement and superseding ADR; service extraction is not on this roadmap.
