# Functional requirements

Status: specified, not implemented. All behaviour is project design under A-01
through A-05 in [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md).
“Must” defines acceptance for the phase that introduces the capability.

## Requirement catalogue

| ID | Requirement | Acceptance evidence | First phase |
| --- | --- | --- | --- |
| FR-01 | Authenticate human and machine callers; enforce role and resource scope in the backend. | Missing/invalid identity is rejected; viewer writes and cross-scope requests are denied even when invoked directly. | P3 |
| FR-02 | Register and update pipelines, stages, owners, criticality, expected schedule, and health policy using versioned records. | Valid records round-trip; duplicate keys and invalid schedules fail validation; stale updates return a conflict. | P3 |
| FR-03 | Maintain directed pipeline/stage/dataset dependency edges and graph versions. | Reject cycles, self-edges, and unknown nodes; a branched graph returns the correct transitive dependants once each. | P3 |
| FR-04 | Run deterministic synthetic ingestion, validation, transformation, and publication scenarios from the backend codebase. | A fixed fixture/seed produces expected records and stage outcomes; explicitly selected faults affect only allowlisted demo resources. | P4 |
| FR-05 | Validate and durably ingest versioned run, stage, heartbeat, quality, and infrastructure observations. | Repeating a source/event ID has one domain effect; conflicting duplicate payloads are rejected or quarantined; no success acknowledgement precedes durable commit. | P4 |
| FR-06 | Evaluate deterministic failure, timeout, freshness, quality, and later consumer-lag rules. | Versioned thresholds and injected clock produce reproducible healthy/degraded/failed/unknown results; missing data never means healthy. Lag rules activate only in P8. | P4 |
| FR-07 | Create, correlate, acknowledge, and track incidents with severity, ownership, evidence, and transition history. | Repeated symptoms update one active fingerprint; illegal transitions fail; an operator's disposition retains a reason and audit entry. | P5 |
| FR-08 | Compute potential downstream impact from observed failure and a saved graph version. | Known reachable nodes are listed with dependency paths; observed failure and predicted risk are labelled separately; incomplete lineage is disclosed. | P5 |
| FR-09 | Produce structured investigations using bounded read-only tools and cited evidence. | Every factual conclusion references accessible evidence; unsupported output is rejected or labelled a hypothesis; provider timeout returns an incomplete report with deterministic findings. | P6 |
| FR-10 | Create an immutable, versioned remediation proposal from an allowlisted action definition. | Proposal includes target/environment, typed parameters, evidence snapshot, risk, preconditions, expiry, rollback/compensation limits, and verification plan; arbitrary commands are rejected. | P7 |
| FR-11 | Approve, reject, revoke, or expire a specific proposal version. | Requester cannot approve their own proposal; permission, expiry, target state, and proposal digest are rechecked at execution; changes require fresh approval. | P7 |
| FR-12 | Execute an approved action with an attempt ledger, concurrency control, bounded runtime, and idempotency policy. | Concurrent execution requests yield one claimed attempt; ambiguous external outcomes become `unknown`; no blind retry can duplicate a non-idempotent side effect. | P7 |
| FR-13 | Verify recovery using fresh observations and explicit success criteria independent of LLM output. | Command success without healthy observations stays unresolved; stale/missing evidence yields inconclusive; recurrence during the observation window prevents resolution. | P7 |
| FR-14 | Record security decisions and domain mutations in an append-only application audit trail. | Domain mutation and required audit event commit together; normal application roles cannot update/delete audit rows; timeline includes actor, time, target, reason, and correlation. | P3 |
| FR-15 | Provide registry, health overview, incident detail, evidence, investigation, approval, and recovery views. | Views enforce backend permissions, paginate results, show timestamps and stale/partial states, and support keyboard navigation. Screens are added with their backend capability. | P3–P7 |
| FR-16 | Add Kafka-compatible streaming and object evidence storage behind adapters when the streaming scenario is implemented. | Replay preserves deduplication; poison events are quarantined; unavailable object evidence is shown explicitly; no second business application appears. | P8 |
| FR-17 | Collect read-only infrastructure health from a scoped demo environment. | Adapter cannot mutate infrastructure; access-denied/timeout states are surfaced; only configured resources/endpoints can be queried. | P8 |
| FR-18 | Provide reproducible build/deployment, health endpoints, backups, restore, and operational procedures. | Clean-environment setup and isolated restore are demonstrated; schema and application versions match; infrastructure changes remain approval controlled. | P2, completed P9 |

## Domain and transition rules

Pipeline health is `healthy`, `degraded`, `failed`, or `unknown`. An explicit failure
signal takes priority while it is still fresh; stale signals and missing coverage
must be visible and cannot be silently promoted to healthy. Overall health combines
required stage status, freshness, and quality according to a versioned policy.

Run state is `queued -> running -> succeeded | failed | cancelled`. A timeout is
recorded as a failure reason. A retry creates a new attempt with its own identity
and references the original run; history is never overwritten by late telemetry.

Incident state is `open -> acknowledged -> investigating -> mitigating -> verifying
-> resolved`. Investigation may be skipped for a documented manual action, and
`investigating -> verifying` permits recovery without platform execution. Failed
or inconclusive verification returns the incident to `investigating`. `mitigating`
requires an execution attempt or documented external action. A separate `dismissed`
disposition requires a human reason and means “not actionable”, not “recovered”.
Recurrence after resolution creates a linked new incident; it does not erase the
previous episode. Acknowledgement never suppresses health checks.

Proposal/approval states are `proposed -> approved | rejected | expired | revoked`.
An approved proposal may be revoked or expire before dispatch. A material change
creates a new proposal version and invalidates the prior approval. Atomic dispatch
marks an approval consumed; revocation after dispatch cannot undo a side effect.

Execution is `queued -> running -> succeeded | failed | unknown | cancelled`.
Cancellation is guaranteed only before dispatch. Recovery evaluation is
`pending -> running -> passed | failed | inconclusive`. Incident state, action
state, and recovery state are separate records.

## Interaction and contract requirements

- Expose versioned JSON endpoints under `/api/v1`; use shared Pydantic boundary
  schemas and an OpenAPI contract. The frontend never connects directly to storage.
- Return a stable error shape with code, safe message, field errors where relevant,
  and correlation ID. Do not expose stack traces or credentials.
- Distinguish unauthenticated, forbidden, missing, invalid, conflict, rate-limited,
  and unavailable results; use consistent HTTP semantics without leaking scoped data.
- Use UTC timestamps with offsets, opaque stable IDs, bounded page sizes, explicit
  sort order, and optimistic record versions for user updates.
- Use caller-scoped idempotency keys for retryable commands. Reusing a key with
  changed content returns a conflict; retention must exceed the supported retry window.
- Redact evidence before persistence/display and provider submission. A redacted
  excerpt records its origin, event time, receive time, and content digest.
- External alerts/chat messages and public publishing require a later feature
  specification and explicit authorisation; the baseline uses in-product timelines.

## AI responsibilities

| Logical responsibility | Inputs and outputs | Authority boundary |
| --- | --- | --- |
| Evidence collector | Scoped incident, time window, approved telemetry queries -> evidence manifest | Read-only; backend authorises each query. |
| Investigator | Manifest and rule findings -> observations, hypotheses, supporting/contradicting evidence, uncertainty | Cannot assert unsupported causes or hide missing data. |
| Impact explainer | Deterministic graph result -> readable explanation | Cannot invent dependency edges or confirmed business loss. |
| Remediation recommender | Evidence and approved catalogue -> typed candidate proposal | Cannot approve or invoke mutations. |
| Recovery summariser | Deterministic verification result -> operator explanation | Cannot override the result or close an incident. |

These are logical steps in one backend workflow, not independent agents deployed
as services. Use a deterministic orchestrator first; no swarm or agent framework
is required. Tool results and model text are untrusted inputs. Numeric model
confidence must not be presented as a calibrated probability.

## Failure scenarios and test mapping

| Scenario | Required result | Requirements |
| --- | --- | --- |
| FS-01: transformation exception | Failed stage and one incident; correct downstream paths and cited error. | FR-04, FR-06, FR-07, FR-08, FR-09 |
| FS-02: late or missing input | Freshness breach; missing telemetry distinguished from a confirmed outage. | FR-05, FR-06 |
| FS-03: duplicate, reordered, or conflicting events | No duplicate effect, no terminal-state regression, conflict visible. | FR-05, FR-07, FR-16 |
| FS-04: malformed payload or quality/schema violation | Reject/quarantine appropriately; mark quality failure without corrupting published output. | FR-04, FR-05, FR-06 |
| FS-05: backend/worker crash or PostgreSQL unavailable | No false durable acknowledgement; committed jobs resume safely; in-flight mutations reconciled. | FR-05, FR-12, FR-18 |
| FS-06: broker outage or consumer lag | Bounded retries and explicit backlog/lag; resume from durable checkpoint. | FR-06, FR-16 |
| FS-07: missing or unavailable evidence object | Investigation and recovery expose incomplete evidence, never fabricated success. | FR-09, FR-13, FR-16 |
| FS-08: model timeout, malformed answer, or injected instruction in logs | Deterministic evidence remains usable; unsupported output and unauthorised tools blocked. | FR-09, FR-10 |
| FS-09: unauthorised, self-approved, expired, or altered proposal | No side effect; denial audited and visible to authorised users. | FR-01, FR-11, FR-14 |
| FS-10: simultaneous dispatch or crash after external effect | One claimed execution; ambiguous outcome reconciled before any retry. | FR-12 |
| FS-11: action succeeds but pipeline remains unhealthy | Verification fails or is inconclusive; incident remains unresolved. | FR-13 |
| FS-12: cyclic or incomplete lineage | Cycle rejected; known impact paths and coverage limitations shown. | FR-03, FR-08 |
| FS-13: infrastructure query denied or exhausted | Scoped adapter reports degraded visibility without privilege escalation. | FR-17 |
| FS-14: backup restoration | Restore isolated state with valid relationships; historical approvals cannot dispatch after restore. | FR-11, FR-18 |

Implementation fixtures must state setup, trigger, expected evidence/state, cleanup,
and exact assertions. See [NON_FUNCTIONAL_REQUIREMENTS.md](NON_FUNCTIONAL_REQUIREMENTS.md)
for quantitative gates and [DEVELOPMENT_ROADMAP.md](../DEVELOPMENT_ROADMAP.md) for order.
