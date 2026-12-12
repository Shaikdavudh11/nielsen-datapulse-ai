# Non-functional requirements

Status: proposed project acceptance targets, not measured results or Nielsen SLAs.
Targets apply only when their owning phase is implemented. Changes to a target
require a documented rationale and updated acceptance tests, never a silent edit
to make an experiment pass.

## Measurement profile

Reference workload: 50 synthetic pipelines, 10,000 historical runs, 100,000 stored
observations, sustained ingestion of 20 observations/second, and 10 concurrent
readers each issuing one paginated request/second. Use a declared combined budget
of 4 vCPU and 8 GiB RAM for the backend and PostgreSQL, plus separately reported
frontend/supporting-infrastructure resources. Record actual hardware, container
limits, software versions, fixture seed, network path, commit, and dataset size.

Warm up for 5 minutes, then measure for 30 minutes. Report sample count, throughput,
error rate, p50/p95/p99, and resource usage together. Do not omit failures from a
latency report without also reporting their count. LLM and external-adapter
latency are measured separately. These numbers bound a portfolio experiment;
they do not estimate Nielsen-scale workloads or establish production capacity.

## Quality requirements

| ID | Requirement and proposed target | Verification / phase |
| --- | --- | --- |
| NFR-01 | Maintain one repository, one frontend, one primary backend, and one PostgreSQL database per environment; all business modules share a release. | Import-boundary and deployment inventory checks, P2 onward. |
| NFR-02 | Under the reference workload, paginated registry/incident reads have p95 <= 500 ms and ingestion acknowledgements p95 <= 1 s; unexpected server errors < 1%. | Repeatable load run against real PostgreSQL, P5 and P9. No LLM latency hidden inside these endpoints. |
| NFR-03 | Detect eligible rule breaches with p95 <= 60 s from durable observation receipt, or from a schedule deadline for missing-input rules. Default rule evaluation interval <= 15 s. | Inject known timestamps and measure incident creation; also report source-to-receive delay, P5. |
| NFR-04 | Preserve acknowledged observations across process restart within the running database's durability boundary; duplicates have one logical effect. | Crash/replay and concurrent-ingestion tests, P4/P8. Host/storage loss remains subject to backup RPO. |
| NFR-05 | For a deployed demo, target 99.5% successful core API availability over 30 days, measured by an external authenticated synthetic read every 30 s. | Count failed, timed-out, and missing probes as unavailable; include maintenance. Report only actual observation duration, P9. No uptime claim from a short local test. |
| NFR-06 | Proposed deployed-demo RPO <= 24 h and RTO <= 60 min for PostgreSQL and required evidence. | Daily encrypted backups and timed isolated restore including schema/configuration recovery; record lost-data interval, P9. These are goals until demonstrated. |
| NFR-07 | Every attempted mutation is authorised server-side; every successful domain command has a durable audit event. No execution without a current, scoped approval. | Positive and negative role/resource matrices, tampering, race, expiry, and audit-failure tests, P3/P7. |
| NFR-08 | Exclude credentials and personal data from repository, logs, metrics, evidence sent to models, and public demos. | Secret scanning, synthetic sensitive-data fixtures, redaction and output-escaping tests, P2 onward. |
| NFR-09 | Every factual AI finding cites valid evidence; absent support produces a hypothesis or abstention. Deterministic operation remains available without the provider. | Versioned evaluation corpus with expected evidence IDs, injection attempts, contradictions, and outages; require zero invalid citations accepted by the validator, P6. Semantic correctness is separately human-reviewed. |
| NFR-10 | An investigation has a default 90 s deadline, <= 10 tool calls, <= 10,000 total model input/output tokens, and <= 2 transient retries within that same budget. | Stub-clock/provider tests and metered integration runs; record exhaustion as partial/incomplete, P6. Monetary ceilings must be configured before paid-provider use. |
| NFR-11 | Bound work: ingestion request <= 1 MiB and <= 100 observations, each <= 256 KiB; list pages default 25, maximum 100. Apply per-principal quotas and bounded queues. | Boundary, oversize, overload, retry/backoff, and quota tests; reject excess before expensive work, P4. Exact quotas are configured and recorded per environment. |
| NFR-12 | Correlate requests, jobs, runs, incidents, and action attempts with structured logs, metrics, and trace IDs; show telemetry age and coverage. | Follow a seeded incident through logs and trace spans; verify metrics contain no raw payloads/high-cardinality IDs, P4/P5. |
| NFR-13 | Core screens support keyboard use, visible focus, labelled controls, text status in addition to colour, and readable loading/error/empty/stale states. | Automated accessibility checks plus manual keyboard review against [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/) as a design target, P3 onward. No certification claim. |
| NFR-14 | Pin dependencies and image references when introduced; build from lockfiles and test migrations against the same supported PostgreSQL major as the deployment. | Clean build, migration, dependency/security checks and version manifest, P2 onward. |
| NFR-15 | All important capabilities have automated acceptance coverage, including failure and unauthorised paths; architecture rules remain testable. | Requirement-to-test mapping for FR-01–FR-18 and FS-01–FS-14, introduced incrementally. Coverage percentage alone is not a release gate. |
| NFR-16 | Store UTC event/receive timestamps and preserve ordering/version information. Use optimistic concurrency or locks for competing state transitions. | Clock-skew, late-event, lost-update, and concurrent-dispatch tests, P4/P7. |

## Retention, lifecycle, and evidence integrity

Initial synthetic-demo defaults: raw diagnostic excerpts and objects 7 days;
normalised observations and operational metrics 30 days; incident summaries,
investigation reports, remediation records, and audit metadata 90 days. Active
incidents retain the minimal redacted evidence they require until closure, then
enter the applicable retention window. Limit this extension with an operator
review so unresolved incidents cannot retain unlimited payloads.

Cleanup must preserve referential integrity and leave explicit “expired/unavailable”
metadata for cited evidence. A digest identifies a redacted snapshot; it cannot
reconstruct deleted evidence or prove source truth. Deduplication keys remain for
at least 30 days; replay older than that is a controlled import requiring its own
deduplication strategy, not an automatic replay of action-producing events.

Application roles cannot modify audit history. A separate maintenance role performs
documented retention cleanup and records it. Database administrators can still
alter storage; append-only application access is not a claim of tamper-proof audit.
No raw prompt history or sensitive payload is retained merely for debugging.

## Reliability and degradation

- PostgreSQL failure blocks durable commands and approval/dispatch; never return a
  success that exists only in process memory.
- Broker/object-store/provider failures affect their dependent capabilities and
  appear as degraded status. They do not mark unrelated pipelines healthy or stop
  registry reads when PostgreSQL remains available.
- Readiness checks critical application/database/schema readiness. Liveness checks
  process health without restarting the app merely because an optional provider is down.
- Use timeouts, jittered bounded retries, connection-pool limits, queue age metrics,
  and backpressure. Do not retry invalid input, forbidden requests, or unknown
  mutation outcomes as if they were transient reads.
- Default recovery policy: two new successful synthetic runs plus five minutes
  without a renewed breach, with quality and freshness passing. Policies for
  differently scheduled pipelines must be explicitly versioned; missing evidence
  produces `inconclusive`, not recovery.

## Observability and operating evidence

Capture API rate/errors/duration; ingestion acceptance, rejections, conflicts and
deduplication; queue depth/age and exhausted attempts; telemetry freshness;
incident creation and detection delay; evidence/provider failures and AI usage;
approval denials/expiry; action outcomes; and verification outcomes. Labels use
bounded categories (route template, result, action kind), not incident/user IDs.
IDs belong in access-controlled logs and traces.

Alert policies must distinguish workload failures from monitoring failures. A
dashboard must disclose last collection time. Logs, metrics, and traces support
diagnosis; the domain database and audit records remain the workflow authority.
Retention, access, and backup behaviour apply to supporting systems as well.

## Testing strategy and evidence policy

| Layer / directory | Responsibility |
| --- | --- |
| `tests/unit/` | Rules, graph traversal/cycle rejection, state machines, redaction, policies, deterministic recovery, model-output validation with fake clocks and adapters. |
| `tests/integration/` | Real PostgreSQL constraints, transactions, migrations, durable jobs, RBAC, audit atomicity, concurrent dispatch; later broker/object adapter contracts. |
| `tests/e2e/` | Operator and approver journeys through the frontend/API, including denied actions, provider outage, failed verification, and accessibility. |
| `tests/failure-scenarios/` | Versioned FS-01–FS-14 fixtures; isolated fault injection, replay, interrupted execution, and restore exercises. |

Use disposable data/resources and explicit cleanup. No fault test may target an
unlisted environment. Load, restore, and paid-model evaluations are separately
invoked and report resource/cost use. Fast deterministic checks run in CI when
application work begins; slower integration and scheduled exercises are added
with their features. Quarantined/flaky tests must be visible, not silently ignored.

For every release record requirement IDs, commands, environment, commit, outcomes,
and known failures. The specification baseline validates documentation only; this file does not
assert that any runtime test, benchmark, security control, or restore has passed.
