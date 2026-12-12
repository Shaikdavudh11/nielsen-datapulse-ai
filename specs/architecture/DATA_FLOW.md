# Data flow

Status: design for synthetic project data, not Nielsen production pipelines.
The synthetic streaming infrastructure introduces the Kafka/MinIO portion early under
[synthetic streaming infrastructure feature](../features/005-synthetic-data-infrastructure.md). Implemented flow:
strict synthetic event -> Redpanda -> telemetry receipt reservation -> MinIO JSON
artifact -> stored receipt -> committed offset. The broader authenticated
control-plane ingestion, incident and remediation flows below remain designs.
Refer to [FUNCTIONAL_REQUIREMENTS.md](../requirements/FUNCTIONAL_REQUIREMENTS.md)
for FR/FS IDs and [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) for storage ownership.

## Data plane and reliability control plane

The demonstration data plane produces synthetic viewing-like events with a fixed
seed and no personal identifiers, validates an explicit fixture schema, aggregates
counts, and publishes a synthetic output. Its purpose is to expose observable
failures; it does not implement audience measurement or a Nielsen methodology.
The reliability control plane receives metadata and evidence about those stages,
correlates incidents, investigates, and controls remediation.

```mermaid
flowchart LR
    G[Synthetic fixture generator] --> I[Ingest stage]
    I --> Q[Schema and quality validation]
    Q --> T[Deterministic transformation]
    T --> D[Synthetic output dataset]
    I -. run and stage observations .-> C[Backend telemetry module]
    Q -. quality observations .-> C
    T -. progress and errors .-> C
    D -. freshness and output checks .-> C
    C --> R[Rules and incident correlation]
    R --> A[Impact and evidence-backed investigation]
    A --> P[Typed remediation proposal]
    P --> H[Authorised human approval]
    H --> E[Constrained execution]
    E --> V[Fresh recovery observations]
    V --> R
```

All stage implementations and scenario controls belong to the same backend codebase.
Start with bounded fixtures and PostgreSQL run/evidence metadata. P8 adds a
Kafka-compatible transport between synthetic production and consumption and MinIO
for bounded artifacts. It does not introduce independent business services or a
general-purpose ETL engine.

## Event contract and ingestion

An observation envelope includes `schema_version`, `event_id`, `source_id`,
`environment_id`, `pipeline_id`, `run_id`/`stage_id` where applicable, event kind,
`occurred_at`, server-assigned `received_at`, optional source sequence, correlation
ID, trace context, and a bounded typed payload. A source has an assigned scope;
the authenticated source identity is checked against the envelope rather than
trusted from the payload. Payload schemas are versioned by event kind.

1. Authenticate and authorise the source, enforce size/rate limits, validate the
   schema and referenced catalogue identities, then redact prohibited content.
2. Compute a canonical digest and check the unique `(source_id, event_id)` key.
   An identical replay returns the existing result; changed content with the same
   key creates a conflict/security signal, not a silent overwrite.
3. In one database transaction store the accepted observation, update applicable
   run/stage state, append required audit metadata, and enqueue rule-evaluation work.
4. Return acceptance only after commit. On database failure, reject with a retryable
   failure; the sender keeps the event. No unbounded in-memory durability buffer.
5. A rule evaluator uses event time for domain windows and receive time for
   ingestion delay. Unknown schemas and impossible references are rejected or
   quarantined with a redacted reason and no domain effect.

Late events may add historical evidence but cannot regress a terminal attempt.
Source sequence/version checks govern state changes when available; otherwise
explicit transition rules resolve ambiguity and flag incomplete ordering. Clock
skew is recorded. Never assume global order across sources or broker partitions.

## Streaming and artifact flow, introduced at P8

Use a stable pipeline/run partition key for related demo events and a versioned
envelope. Topic names, partition count, retention, consumer groups, and whether
Kafka or Redpanda is selected must be fixed in the P8 feature specification.
The Kafka-compatible protocol is an adapter contract, not a claim that brokers
have identical operational/licensing properties.

The consumer commits its broker offset only after the database transaction commits.
A crash between those commits causes replay, handled by ingestion deduplication.
The design therefore uses at-least-once delivery with idempotent domain effects;
it does not promise exactly-once external execution. A poison event's redacted
quarantine record must be durable before its offset is advanced. Queue limits,
backoff, lag measurements, and replay windows are explicit operating settings.

For outbound broker events, persist an outbox record with the domain change, then
publish asynchronously. A publish/ack crash may duplicate the event, so consumers
also deduplicate. Cross-module calls never require Kafka.

For large evidence objects, first upload a bounded, redacted object with a digest,
then commit its metadata reference. A failed database commit can leave an orphan
object; a scheduled cleanup removes only unreferenced objects older than a grace
period. Missing/corrupt referenced objects mark evidence unavailable and raise an
operational signal. There is no atomic object-store/database commit. Objects use
generated keys, controlled prefixes, and restricted access; never fetch arbitrary
URLs embedded in logs or model output.

## Detection, correlation, and impact

Rule inputs are explicit run failures, heartbeat absence, expected completion
deadlines, freshness, quality results, and later lag/infrastructure observations.
Versioned thresholds define severity and debounce windows. Silence indicates a
visibility/freshness problem; it does not prove a specific root cause.

An active incident fingerprint uses environment, pipeline, affected stage or
resource, and rule identity. Uniqueness/locking prevents concurrent duplicate
episodes; repeating symptoms append evidence and update the timeline. Save the
rule version and graph snapshot version used to assess the incident.

Traverse directed dependencies from affected nodes to find reachable downstream
stages/datasets. Include paths and coverage limits, and deduplicate nodes. A
reachable node is potentially affected until observations establish its state.
Do not infer lost revenue, customer impact, or a real organisation's dependencies
from a synthetic graph. Graph updates do not rewrite historical assessments.

## Investigation flow

1. Create a scoped investigation job and evidence manifest for an incident/time
   window. Record evidence IDs, event/receive times, source, digest, redaction
   version, and availability.
2. Run deterministic summaries and graph analysis first. Optional model/tool calls
   read only authorised evidence through typed, bounded interfaces.
3. Validate structured output: observations, hypotheses, supporting and contradicting
   evidence IDs, missing data, uncertainty, and optional catalogue action suggestions.
4. Reject unknown evidence IDs and forbidden tools. Record model/provider identifier,
   prompt-template version, tool inputs/outputs in safe summary form, usage, and
   errors. Evidence text remains untrusted even after redaction.
5. On budget exhaustion or provider failure, publish a partial report retaining
   deterministic results. No unsupported diagnosis is promoted to fact.

## Approval, action, and recovery flow

```mermaid
sequenceDiagram
    participant O as Operator
    participant B as Backend workflows
    participant DB as PostgreSQL
    participant H as Separate approver
    participant X as Allowlisted executor
    participant V as Verification module
    O->>B: Request proposal for specific target
    B->>DB: Save proposal version, digest, evidence and plan
    H->>B: Approve reviewed version within scope
    B->>DB: Store approval and audit atomically
    B->>DB: Recheck policy/expiry; consume approval; claim attempt
    B->>X: Execute typed action with stable attempt key
    X-->>B: Result or ambiguous timeout
    B->>DB: Record outcome and audit
    B->>V: Evaluate fresh post-action observations
    V-->>B: Passed, failed, or inconclusive with evidence
    B->>DB: Update verification and permitted incident state
```

The immutable proposal binds target/environment, action catalogue version, typed
parameters, policy version, evidence snapshot, expected resource version, expiry,
rollback limitations, and a verification plan. At dispatch, recheck approval,
current authorisation, active incident, current resource preconditions, and execution
enablement. A changed proposal or unsafe drift needs a new approval.

Dispatch atomically consumes the approval and creates the claimed attempt before
calling outside the database. The backend uses a per-target concurrency guard and
stable idempotency key. The executor must support conditional/idempotent operations
or a reliable reconciliation query; otherwise the action stays recommendation-only.
A timeout or crash after dispatch is `unknown`, never automatically “failed and
safe to retry”. Reconcile external state before resuming. Approval revocation stops
undispatched work, but cannot retroactively undo an issued operation.

The first executable action is a bounded retry of a failed synthetic run, producing
a new attempt. No Terraform apply, deletion, arbitrary shell, unrestricted pod
restart, or IAM change is in the baseline action catalogue. Future action types
need their own safety/compensation/verification specification. Compensation can
also be disruptive and requires its own approval unless the exact bounded action
was explicitly included in the approved plan.

Verification uses observations newer than the recorded action boundary (or a
documented external-recovery boundary), correct run/attempt IDs, and a versioned
policy. The default recovery window is defined in
[NON_FUNCTIONAL_REQUIREMENTS.md](../requirements/NON_FUNCTIONAL_REQUIREMENTS.md).
Provider text and command exit codes cannot substitute for the checks. A successful
verification authorises a workflow transition to resolved; failure/inconclusive
returns the incident to investigation with evidence preserved.

## Reconciliation, retention, and restore

Background reconciliation finds expired read-job leases, incomplete object
references, outbox backlog, and unknown execution outcomes. Every retry obeys the
original job scope/budget; elevated credentials are not a recovery strategy.
Backpressure is visible to users and operators.

Retention cleanup follows NFR lifecycle rules, preserves current incident evidence
and relational integrity, and marks expired citations. Restored environments start
with dispatch disabled and a new deployment epoch; approval epochs from the backup
cannot execute. Reconcile jobs and external effects before permitting fresh
approvals. Test these paths with FS-03, FS-05, FS-06, FS-07, FS-10, and FS-14.
