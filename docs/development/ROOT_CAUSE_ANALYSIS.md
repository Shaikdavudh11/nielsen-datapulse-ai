# Root cause and downstream impact analysis

This local operator workflow is part of the existing FastAPI application codebase.
It correlates recorded evidence and ranks hypotheses deterministically; it does not
prove causation, call an LLM, execute remediation or resolve incidents. It models a
synthetic portfolio pipeline, not Nielsen production infrastructure.

```mermaid
flowchart LR
    Source --> Kafka --> Consumer --> ETL --> Dataset --> Downstream[Downstream Service]
```

The downstream service is a logical dependency, not another deployed business service.
The feature contract is [specification 010](../../specs/features/010-root-cause-impact.md).

## Operator commands

Use the existing explicit privileged bootstrap/migration procedure to upgrade the
chosen local application database to **0008**. This adds immutable
`catalog_graph_versions`; runtime privileges are SELECT/INSERT, with audit in the
same transaction. Tests migrate only their disposable database, not retained data.
Use the configured runtime database credentials for these commands from `apps/backend`:

```sh
.venv/bin/python -m datapulse.investigation_cli graph-init
.venv/bin/python -m datapulse.investigation_cli graph-show --version 1
.venv/bin/python -m datapulse.reliability_cli list --status open
.venv/bin/python -m datapulse.investigation_cli analyze YOUR_INCIDENT_UUID --graph-version 1
.venv/bin/python -m datapulse.investigation_cli show YOUR_INVESTIGATION_UUID
.venv/bin/python -m datapulse.investigation_cli list --incident-id YOUR_INCIDENT_UUID
```

`graph-init` idempotently registers the six-node graph. A conflicting version is
rejected. To change dependencies, save a reviewed graph JSON with a new positive
`version`, then use `graph-register < graph.json`. Its document has `pipeline`
(`synthetic-audience-v1`), `version`, `complete`, `nodes` (`id`, `kind`) and `edges`
(`source`, `target`). `graph-show` returns an envelope; edit/register its `graph`
member, not the envelope. Input is limited to 65536 UTF-8 bytes, 64 nodes and 256
edges. Duplicate nodes/edges, unknown endpoints, self-edges and cycles are rejected.
Retain the source/kafka/consumer/etl/dataset IDs for the existing evidence mapping;
additional graph nodes have potential impact until corresponding evidence exists.
Set `complete:false` when dependencies are missing. These commands are trusted
local administration; production mode refuses them until identity is implemented.

`analyze` selects the incident's rule/component, fixes the window around its opening
time, reads saved related evaluations and ETL history, then optional external
sources. It traverses dependencies, classifies observed and possible downstream
impact, ranks causes, and saves a report in existing investigation history. All
external reads occur outside database transactions. Start/final audit writes are
atomic; finalized reports cannot be rewritten. Graph updates do not alter prior
reports. A crash or oversized report leaves a visible running attempt; inspect and
start a new investigation. Exit 0 includes partial reports. `ask` retains its prior
bounded model-assistance behavior; temporal RCA is the explicit `analyze` command.

## Reading a report

The new `report.analysis` field contains:

- `graph`, `graph_digest`, `anchor`, `as_of`, window and policy: the exact inputs.
- `evidence`: sanitized timestamped signals, identifiers and source coverage.
- `confirmed_evidence`: observed records, not confirmed explanations. Fixture
  reports explicitly carry `origin:simulation` throughout.
- `related_failures`: other connected components with in-window failure observations.
- `impact`: a canonical shortest path from each failing origin, with
  `observed_failure`, `observed_recovery`, `observed_healthy`, or `potential_impact`.
- `ranked_causes`: hypotheses, supporting/contradicting evidence IDs, rank factors
  and explanations. `probable` is heuristic support, never experimental proof.
- `excluded` and `limitations`: rejected time/scope observations and incomplete,
  disabled, truncated or unavailable sources. Duplicate copies can appear in
  `excluded` while one observation with that ID remains accepted.

Impact is a historical assessment at the end of the window. It is not a live
health verdict, a customer outage count, financial loss or verification of recovery.
A missing observation never establishes an outage or a healthy state. A healthy
individual metric is not enough to mark an entire component recovered.

Ranking adds direct mechanism support (25–45 points), strict temporal precedence
(+15), independent source-family corroboration (up to +10), and reachable later
failures (up to +15). Intervening health subtracts up to 50 and a mechanism after
the incident subtracts 40. Scores are clamped to 0–100; deployment-only association
is capped at 50. Probable requires a direct mechanism, score at least 60, non-late
occurrence and primary failure evidence. These are **not probabilities**. Deployment
revision creation is context, not evidence that a rollout succeeded or caused failure.
Weak/absent evidence yields `undetermined`. All causes remain hypotheses.

## Evidence configuration and bounds

Configure `DATAPULSE_ROOT_CAUSE` as JSON. Defaults:

```json
{"before_seconds":300,"after_seconds":120,"cpu_cores_threshold":0.8,"memory_ratio_threshold":0.9,"observability_enabled":false,"kubernetes_enabled":false}
```

The window ends no later than collection time. Maximum before/after are 3600/600
seconds. CPU is cores, not a percentage; memory is working-set/limit ratio. Thresholds
and window values are retained per report. Stored reliability evaluations retain
original thresholds and heartbeat-qualified lag; stale lag is not a broker outage.
Related incident queries require the same consumer group and either group-level or
exact bound-job scope. ETL history reads only that job; job-less incidents do not
scan other jobs. Saved evaluations are sampled history, so coverage remains partial.

Opt-in readers use fixed endpoints, with no model-controlled hosts, URLs, queries,
namespaces or shell commands. Bodies are capped at 262144 bytes, requests use a
4-second socket timeout and no retries, proxies or redirects. Timeouts are per
socket operation, not a hard total workflow deadline. Runtime retention is at most
eight distinct observations per category: first seven and latest. Dropped records
are disclosed as truncation; raw payloads are never persisted. Reports retain the
existing 131072-byte guard. Missing historical data cannot be reconstructed.

| Reader | Fixed scope | Retained evidence / limits |
| --- | --- | --- |
| Prometheus | `prometheus:9090/api/v1/query_range`; namespace datapulse, container consumer/redpanda | One peak breach per series, original timestamp; CPU rate and memory/limit ratio; 15-second step, 20 series/query, 281 samples/series. Non-finite samples ignored; partial coverage. |
| Loki | `loki:3100/loki/api/v1/query_range`; `{service_name="datapulse-backend"}` | Recognized `consumer.failed` with matching group and `etl.finished` with matching job/state; at most 49 returned entries (50 is treated as possibly truncated). No raw prose. Older consumer logs without group cannot be attributed. |
| Kubernetes | Verified TLS to `kubernetes.default.svc`; datapulse pods, events and ReplicaSets | At most 30/50/30 records; reject pagination. Pod UID/Deployment owner links map known consumer/redpanda workloads. Explicit OOM termination times, allowlisted event reasons/times, numeric revision plus creation time. Generic `BackOff` and `Failed` messages are not interpreted. |

These local fixed workload mappings assume the registered synthetic graph represents
the configured consumer/broker. They are not a general multi-pipeline or multi-cluster
inventory. Do not repurpose the mapping for unrelated workloads.

Optional monitoring reads require a backend process on the intended local network
where those service names resolve. Optional Kubernetes reads additionally need the
separate [root-cause-reader RBAC](../../infrastructure/kubernetes/root-cause-reader.yaml).
It grants only get/list on pods/events and apps/replicasets in `datapulse`; no Secrets,
exec, writes or cluster-wide access. Its service account disables automatic token
mounting. A deliberately configured diagnostic process using the same backend image
can explicitly mount its token/CA at the standard service-account path. Do not widen
the normal API permissions. This manifest is not in the default deployment stages
and was not applied in this phase. Review infrastructure changes before deploying.

## Reproduce the synthetic demonstration

No database, network access, Kubernetes startup or fault injection is needed:

```sh
.venv/bin/python -m datapulse.root_cause_demo
.venv/bin/python -m datapulse.root_cause_demo --full
```

Three fixed scenarios correlate upstream evidence with lag, ETL input deficit and
an incomplete dataset: consumer OOM, consumer image-pull failure after a revision,
and broker scheduling failure. Output includes citations and downstream paths.
Each leading cause is a hypothesis; downstream-service status remains potential
impact. See [verification evidence](../testing/ROOT_CAUSE_ANALYSIS.md) for actual
results and the distinction between real database tests and simulated adapters.
