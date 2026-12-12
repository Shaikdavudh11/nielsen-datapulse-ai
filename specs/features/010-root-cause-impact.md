# Temporal root cause and downstream impact analysis

The root cause and downstream impact feature implements FR-03/FR-08 and extends FR-09 inside the modular monolith.
No external business service, LLM-authoritative diagnosis or remediation is added.
This is a synthetic portfolio pipeline, never a claim about Nielsen infrastructure.

## Implementation order and ownership

1. Catalog-owned validated DAG and immutable graph versions (migration 0008), with
   audit; incidents-owned downstream traversal through the catalog public contract.
2. Telemetry-owned bounded correlation signal contracts; investigation-owned pure
   temporal correlation and explainable cause ranking, with unit/failure tests.
3. Controlled collection from saved incident metrics, consumer status, ETL history,
   optional Prometheus/Loki and Kubernetes events/ReplicaSet history, with adapter tests.
4. Extend existing immutable investigation reports with graph/evidence/impact/causes;
   local operator analyze command, synthetic demonstrations and PostgreSQL tests.

Dependencies are the existing incident/audit/telemetry/investigation interfaces.
Modules consume public DTOs, never foreign ORM/repositories. No raw logs or new
signal-copy database is needed: sanitized observations are retained in the report.
External reads finish before investigation finalization transactions.

## Graph contract

Default version 1 explicitly models:
Source -> Kafka -> Consumer -> ETL -> Dataset -> Downstream Service.
The downstream service is a logical synthetic consumer, not a deployed microservice.
Graphs contain up to 64 unique named nodes and 256 directed edges. Reject duplicate
nodes/edges, unknown endpoints, self-edges and cycles. Support branches, disconnected
components and an explicit incomplete-coverage marker. Immutable registered versions
have canonical SHA-256 digests; same-version conflicting content is rejected.

The report saves the exact graph/version/digest. Graph changes cannot rewrite old
impact assessments. Traversal deduplicates downstream nodes and records a canonical
shortest path from each failing origin. Potential impact is distinct from observed
failure, observed recovery or a healthy observation; lack of evidence is not outage.
Do not infer financial/customer impact or dependencies outside this declared graph.

## Evidence and temporal scope

The incident rule maps to its observed component (lag is observed at the consumer,
not proof that Kafka failed). Anchor analysis at incident opening time. Default
window: 300 seconds before and 120 seconds after, ending no later than collection
as-of time. Window bounds and metric thresholds are configurable and saved.

Typed signals cover metric, log, kubernetes_event, kafka_status, etl_history and
 deployment categories; graph versions provide the seventh dependency category.
Each signal carries controlled component/code, UTC observed/collected times, numeric
measurement/unit where applicable, group/job scope, safe source reference and origin
(observed or simulation). Raw messages, annotations, environment values and arbitrary
provider prose never enter correlation. Deduplicate equivalent observations;
exclude future/out-of-window, unrelated group/job and unknown-component evidence.
Missing, truncated, disabled and inaccessible sources remain explicit coverage gaps.

Saved incident evaluation values and Kafka heartbeat validity are preserved at their
actual observation time. ETL uses its bound job's execution history; no unscoped job
scan. Optional fixed Prometheus queries collect consumer/broker CPU cores and memory
ratio. Loki queries are fixed to DataPulse service logs and project only recognized
application events, with job filtering. Kubernetes reads only datapulse pods/events/
ReplicaSets; pod UID/owner links map events to known workloads. ReplicaSet creation
and revision are deployment context, not proof of deployment success or causation.
Existing pod-reader permissions remain unchanged; expanded read-only RBAC is opt-in.

## Deterministic analysis

Identify the primary failure component, collect related observed failures, and use
reachability plus event ordering to identify possible upstream explanations.
Candidates include resource exhaustion, image pull failure, consumer crash, broker
connectivity failure, missing input, schema incompatibility and deployment association.

Ranking uses disclosed fixed heuristic points for a direct mechanism, temporal
precedence, corroboration across source families and reachable later failures;
healthy intervening observations and mechanisms occurring after the primary failure
reduce support. Duplicate log/history or metric/Kafka reflections cannot repeatedly
boost a score. Scores are not probabilities or calibrated confidence. A deployment
near a failure alone cannot establish a probable cause. Equal scores use stable
ordering; disconnected events cannot explain this incident.

All ranked causes remain hypotheses. `probable` means supported by the documented
rule/threshold, never experimentally proven. Report confirmed evidence as observed
records/measurements, not confirmed causation. Report contradictory evidence, gaps,
ranking reasons and supporting citations. Unknown or insufficient evidence returns
`undetermined`. No free-form model diagnosis or incident resolution is permitted.

## Runtime and compatibility

A local graph registration command installs the default or a validated stdin graph.
An explicit `analyze` command runs deterministic RCA using a selected graph version
and existing investigation persistence. Prior ask/show/list behavior and old reports
remain compatible; `analysis` is optional on the report schema. Investigation state,
audit and immutable-finalization guarantees remain unchanged. No public mutation API
is added before identity. Hosted mode is refused. No live source is enabled by default.

Synthetic demonstrations explicitly label fixture evidence and never inject it into
real infrastructure. The model has no tool to register a graph or supply signals.
MCP adds no value to this internal workflow and remains deferred.

## Acceptance tests

Cover linear/branched/diamond/disconnected graphs, cycles/unknown nodes, graph version
immutability, all evidence categories, independent related failures, correct ranking,
ordering reversals, stale/future samples, contradictory health, duplicates and scope
isolation. Test source parsing/redaction, bounded queries/RBAC and partial failures.
Demonstrate at least three related-failure scenarios and persist an evidence-grounded
report with a reproducible graph snapshot. Run migration round-trips, prior backend
regressions, type/lint/boundary checks and secret scanning. Commit locally; do not push.

Protocol references: [Loki query API](https://grafana.com/docs/loki/latest/reference/loki-http-api/),
[Kubernetes events](https://kubernetes.io/docs/reference/kubernetes-api/core/event-v1/),
[Deployment history](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Graph checkpoint: validated catalog DAGs, immutable audited versions (0008), and
incidents-owned downstream traversal are implemented. Seven graph unit tests and
five PostgreSQL graph tests passed, including conflict/rollback/mutation guards.
The regression run passed 217 checks; its one graph test assumed input ordering
rather than canonical storage ordering and was corrected, then all five graph
persistence tests passed. Full regression will run again after correlation work.

Correlation checkpoint: typed redacted signals, source-family deduplication,
explicit temporal/scope exclusion, deterministic rank factors and observed-vs-risk
impact labels are implemented. Eight focused correlation tests, Ruff and strict
mypy passed. A direct mechanism uses 25–45 points; strict precedence adds 15,
independent source-family corroboration adds at most 10, later reachable failures
add at most 15, intervening health removes up to 50, and a post-failure mechanism
loses 40. Scores are clamped to 0–100; deployment association is capped at 50.
Probable requires direct mechanism support, score >= 60, non-late occurrence and
observed primary failure. Exact factors and citations are retained in each result.

Collection checkpoint: saved related evaluations are scoped by consumer group and
bound job; their original values/thresholds are retained. ETL history is job-bound.
Opt-in Prometheus/Loki and Kubernetes event/ReplicaSet readers use fixed targets,
bounded GETs and safe projections. Ambiguous generic Kubernetes `BackOff` events
are not classified from arbitrary message text. Runtime retention is at most eight
observations per category (first seven plus latest, with explicit truncation),
within the report storage budget. Thirteen source tests, eight correlation tests,
three architecture checks, two PostgreSQL collection tests, Ruff and mypy passed.
Live monitoring/Kubernetes readers have not been exercised against a running cluster.

Report checkpoint: `graph-init`, bounded stdin `graph-register`, `graph-show`, and
`analyze <incident-id> --graph-version N` reuse the local operator CLI. The existing
immutable investigation stores the complete optional `analysis` document; old
reports and ask/show/list remain compatible. RCA explicitly runs offline and never
calls an LLM. Three PostgreSQL RCA tests plus nine prior investigation-history tests
passed, including scope, graph snapshot retention, immutability, partial evidence,
CLI round-trip and legacy report validation. Ruff and strict mypy passed.

Final acceptance checkpoint: three reproducible labeled synthetic scenarios rank
consumer memory exhaustion (80), consumer image-pull failure (80), and Kafka
scheduling failure (75), with direct observed downstream failures distinguished
from potential service impact. These heuristic scores are not accuracy estimates.
The full backend regression passed 248 tests with no skips, Ruff/format and strict
mypy passed, local documentation links resolved, and the complete root cause analysis diff
passed secret scanning. See the [operator guide](../../docs/development/ROOT_CAUSE_ANALYSIS.md)
and [verification report](../../docs/testing/ROOT_CAUSE_ANALYSIS.md). Optional live
readers were tested with fixtures, not against running monitoring/Kubernetes APIs.
