# Root Cause Analysis Verification Evidence

Verified locally on 2026-12-13 (Asia/Kolkata), with Python 3.13 and an isolated
PostgreSQL 17 test instance. This is independent portfolio work with synthetic data.
No Nielsen system, live LLM, cloud resource or running Kubernetes cluster was used.

## Results

The complete backend suite passed **248 tests, no skips** (42 more than the prior
206-test baseline). This includes all prior application, ETL, reliability and
investigation tests. Ruff lint/format and strict mypy passed for 92 backend source
files. Migration head is **0008**. No dependency was added.

From `apps/backend`, the full-suite command was:

```sh
DATAPULSE_TEST_DATABASE_URL='postgresql+psycopg://shaik@localhost:55434/datapulse_test_p04?host=/private/tmp/datapulse-p04-pg' DATAPULSE_ALLOW_TEST_RESET=1 .venv/bin/pytest -q --tb=short
```

This is a password-free disposable local database. Reproduction must use a dedicated
`datapulse_test_` database and explicit reset opt-in. Tests downgrade/upgrade it;
never use retained application data. Retained databases still require the normal
reviewed bootstrap/migration procedure.

| Area | New tests | Verified behavior |
| --- | ---: | --- |
| Graph/impact units | 7 | Linear, branched, diamond and disconnected reachability; invalid graphs; canonical digest and impact states. |
| Graph PostgreSQL | 5 | Version registration/conflict, audit rollback and update/delete/truncate guards. |
| Correlation units | 8 | Correct ranked cause, late causes, health contradictions, deployment-only abstention, time/group/job scope, replay deduplication, missing evidence and metric integrity. |
| Source units | 13 | Fixed queries, finite numeric peaks, original timestamps, log scope/redaction, Kubernetes UID ownership/history, bounded transport/pagination and opt-in RBAC. |
| Collection PostgreSQL | 2 | Related-history group/job isolation, original thresholds, failed readers, disabled network paths and explicit retention truncation. |
| Report PostgreSQL | 3 | Immutable persisted analysis/graph, incident unchanged, offline operation, legacy schema compatibility, CLI registration/analysis/show and real ETL evidence with partial coverage. |
| Synthetic demonstrations | 4 | Three failure chains with supported leading hypotheses, cited observed failures vs potential impact, and reproducible CLI output. |

Existing PostgreSQL tests also verify Alembic round-trips, metadata agreement,
atomic investigation audit/finalization and concurrent finalization. Source and
adapter tests use synthetic responses; passing them does not establish live
Prometheus, Loki or Kubernetes API compatibility in this phase.

## Demonstration observed

Executed `.venv/bin/python -m datapulse.root_cause_demo`. It performed no I/O beyond
printing the three deterministic synthetic analyses:

| Scenario | Leading hypothesis | Heuristic score | Assessment |
| --- | --- | ---: | --- |
| consumer-oom | Consumer memory exhaustion | 80 | probable |
| consumer-image-pull | Consumer image-pull failure | 80 | probable |
| broker-scheduling | Kafka scheduling failure | 75 | probable |

Each scenario includes later consumer lag, ETL missing input and dataset
incompleteness. OOM additionally correlates a memory metric, a deployment context
record, Kubernetes OOM and a consumer failure log. The image-pull scenario keeps
revision context separate from the observed mechanism. The broker scenario orders
scheduling failure before a failed broker probe and downstream symptoms.

Scores express the disclosed rule factors, **not percentages or measured accuracy**.
All causes remain hypotheses. ETL and dataset have observed fixture failures;
downstream-service impact is potential. Reports retain synthetic origin, citations,
window, graph digest and canonical downstream paths. `--full` prints all evidence.
No infrastructure fault was injected.

Separately, real ETL processing against PostgreSQL generated a persisted failed job
with `incomplete_input` and a real saved incident. The production workflow read
those records, saved a partial analysis with disabled-source gaps, and read it
back unchanged. A second persistence test injected explicitly labeled simulated
observations to verify saving a probable RCA report without calling a model.

## Corrections and limitations

An early graph persistence test compared canonical stored order with input order;
it failed, was corrected to compare canonical content, and then passed. Formatting
and type issues were corrected before successful checks. The final 248-test run
has no unresolved failure; earlier incomplete runs are not reported as passing.

Runtime source history is bounded and may be missing, sampled or truncated.
The graph covers only declared dependencies. No causal proof, model accuracy,
throughput/latency improvement, financial impact, hosted authorization or recovery
verification is claimed. CLI access is trusted-local only; frontend/API behavior
was not changed, so frontend/browser tests were not rerun. Optional reader RBAC was
not applied and the Kubernetes node remained stopped. All code commits are local.

Final hygiene checks: all local Markdown links in the eight changed/reference
documents resolved; `git diff --check` passed; Gitleaks scanned the complete staged
root cause analysis diff from `d04673e` and found no leaks. The isolated PostgreSQL test
instance was stopped after verification. Retained application data was unchanged.
