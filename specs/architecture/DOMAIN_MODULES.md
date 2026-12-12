# Domain ownership and initial entity design

The database and domain foundation refines the existing modular monolith, retaining its owning module names.
Each row defines service, domain/schema, repository and test responsibilities.
Deferred modules gain executable layers and routes only with their feature; this
avoids empty implementations and tables without a use case.

## Capability boundaries

| Requested capability | Owner | Service / domain and schemas | Data access and API gate | Required unit tests when implemented |
| --- | --- | --- | --- | --- |
| Authentication | identity | Resolve principal, authorise; User, Role, Permission DTOs | Identity repository; external identity integration before protected routes | Inactive principal, missing/scoped grant, deny by default |
| Pipeline management | catalog | Register/version graph; DataSource, Pipeline, PipelineStage, Dataset | Catalog repository; authenticated CRUD | Unique stage order, cycles, invalid references, optimistic conflicts |
| Data ingestion | telemetry | Accept observation; validated source/event identity | Telemetry repository; authenticated ingestion | Duplicate and late event, invalid payload, source scope |
| Processing | telemetry | Schedule/transition ProcessingJob; lease and attempt contracts | Job repository; same-backend runner | Invalid transition, expired lease, fencing, retry exhaustion |
| Data quality | telemetry | Evaluate versioned quality rule/result | Quality repository when persisted; authorised result reads | Threshold edges, missing data, deterministic evaluation |
| Infrastructure monitoring | telemetry | Normalise observations through read-only adapter ports | Evidence repository; authorised queries | Timeout, stale signal, redaction, bounded labels |
| Incident management | incidents | Correlate/transition Incident and IncidentEvent | Incident repository; authorised incident routes | Fingerprint deduplication, illegal transition, ordering |
| AI orchestration | investigation | Bounded investigation workflow and provider/tool ports | Investigation repository; authorised start/read | Budget exhaustion, cancellation, untrusted tool evidence |
| Root cause analysis | investigation | Evidence-backed hypotheses, heuristic rank factors and references | Same investigation store; no parallel RCA database | Missing evidence, contradictory evidence, unsupported claims |
| Remediation | remediation | Versioned proposal, approval and execution contracts | Action repository; authenticated approval gates | Expiry, replay, self-approval, idempotency, stale state |
| FinOps | reporting | Cost estimate with currency, interval, source and uncertainty | Read-only projections; no billing mutations | Missing price, stale estimate, unit conversion |
| Reporting | reporting | Scoped summaries/projections through public module interfaces | Read-only queries after identity | Scope filtering, pagination, missing/partial data |

Audit is an additional shared domain capability, not a business service. Its public
service validates and appends immutable events; a repository writes only its own
table. Unit tests cover validation and orchestration; PostgreSQL tests cover actual
persistence, rollback and mutation guards. No audit HTTP routes until authorisation.

Existing verification/simulation owners remain unchanged. Reporting may call public
read interfaces of catalog, telemetry, incidents, investigation, remediation and
identity. Other modules never depend on reporting. Application workflows coordinate
cross-module operations and own transactions. No cross-module ORM imports, joins,
repository imports, or direct writes. Shared platform code never imports business
modules; migration metadata assembly is an explicit composition-root exception.

## Entity designs and table gates

All IDs are UUIDs, times are UTC timestamptz, foreign keys indexed. Stable relational
references use foreign keys once both owning features exist. Do not use cascading
deletes for operational history. JSONB is bounded and versioned, never a substitute
for approval/state invariants. API schemas are distinct from private ORM models.

| Entity | Owner / proposed fields and invariants | Introduction gate |
| --- | --- | --- |
| Users | identity: id, issuer+subject unique, display name, active, created_at; no local password by default | External principal resolution |
| Roles | identity: id, unique name, description; scoped user grants via association records | RBAC |
| Permissions | identity: id, unique action/resource key; role associations | RBAC |
| DataSources | catalog: id, unique name, kind, secret reference, created_at; never credential material | Source registration |
| Pipelines | catalog: id, unique name, source_id, status, version, created_at | Pipeline registration |
| PipelineStages | catalog: id, pipeline_id, name, position, kind; unique pipeline/name and pipeline/position | Stage graph |
| ProcessingJobs | telemetry: id, pipeline/stage reference, state, attempt, available_at, lease owner/expiry, claim token, dedupe key | Durable processing |
| Datasets | catalog: id, unique logical name, producing stage, schema version, location reference | Lineage/quality |
| Incidents | incidents: id, pipeline_id, fingerprint, severity, state, opened/resolved times, version | Detection/correlation |
| IncidentEvents | incidents: id, incident_id, event type, time, actor/evidence references; append-only | Incident timeline |
| Investigations | investigation: id, incident_id, state, evidence manifest, report, model/version, usage/budget | AI investigation |
| RemediationActions | remediation: id, incident/investigation references, immutable proposal/version/digest, state, expiry; approvals/execution attempts added by that feature | Approval-controlled remediation |
| AuditLogs | audit: id, occurred_at, actor_id, action, resource_type/id, request_id; bounded identifier-only fields, append-only | Implemented now: internal audit append/read |

Audit actor IDs are opaque UUID references until identity exists; no fictitious
User table or broken foreign key is created. Retention/admin maintenance requires
an explicitly reviewed migration or privileged operation. Runtime roles should
receive SELECT/INSERT only on audit_logs and no schema ownership. The migration
role owns DDL and is separate from the runtime role in hosted deployments.

The ETL processing feature introduces telemetry-owned ProcessingJob and append-only JobHistory
tables. The explicit manifest provides identities before catalog registration
exists; no fabricated pipeline/stage foreign keys or catalog Dataset table are
added. Completed jobs retain output key/digest as publication metadata. History
uses an internal monotonically increasing integer key to order transitions;
business job identities remain UUIDs. See
[ETL processing feature](../features/006-etl-processing.md) and
[ADR-0002](../../docs/decisions/ADR-0002-durable-dataset-publication.md).

The data reliability feature introduces telemetry-owned immutable delivery evidence and first-storage
completion timestamps, plus incidents-owned Incident and IncidentEvent tables.
The fixed synthetic pipeline/group and optional job UUID form the correlation
scope until the catalogue exists. Telemetry exports typed snapshots and pure rule
results; incidents never imports telemetry ORM models or repositories. Incident
changes and audit records share one transaction through audit's public interface.
Healthy measurements clear a condition only; full incident resolution remains
gated by the later verification workflow. See the [data reliability feature](../features/008-data-reliability.md).

The AI investigation feature introduces investigation-owned runs and immutable finalized reports.
The DataOps Orchestrator composes pipeline, Kafka, ETL and Kubernetes capabilities
through fixed application tools. Public incident/telemetry interfaces expose only
scoped DTOs; audit records share start/finish transactions. External reads/provider
calls occur outside database transactions. The optional provider selects existing
finding IDs and approved hypotheses; it cannot author factual claims or mutate
infrastructure. See the [AI investigation feature](../features/009-ai-investigation.md).

The root cause and downstream impact feature introduces catalog-owned immutable graph versions, telemetry-owned
correlation signal contracts, incidents-owned downstream traversal and scoped
historical evaluations, and investigation-owned temporal ranking. The application
workflow composes these public contracts with fixed read-only evidence adapters;
no foreign ORM access or new business service is added. The existing finalized
investigation report saves the exact DAG and evidence. General catalog entity CRUD
remains deferred. See the [root cause and downstream impact feature](../features/010-root-cause-impact.md).

The safe remediation feature introduces remediation-owned action policies, proposals,
human approvals, execution history and recovery verification. Disruptive actions
remain approval-gated and are executed only through bounded adapter ports; the AI
cannot restart, scale, retry or reprocess directly. Post-action recovery requires
health evidence across pipeline health, lag, freshness, processing success, data
completeness and downstream health, so API success alone is not recovery. See the
[safe remediation feature](../features/011-safe-remediation.md).

The FinOps and reporting feature introduces reporting-owned read-only report
documents and simulated cost intelligence. It consumes public module contracts and
does not persist a second reporting database. Cost reports disclose their source;
simulated estimates are planning signals and cannot be marked or presented as AWS
bills. See the [FinOps and reporting feature](../features/012-finops-reporting.md).

The Terraform and CI/CD feature adds repository-level automation rather than a new
business module. Terraform remains an approved-deployment blueprint and GitHub
Actions enforce PR validation for tests, linting, type checks, dependency scans,
container builds, security scans and deployment validation. See the
[Terraform and CI/CD feature](../features/013-terraform-cicd.md).
