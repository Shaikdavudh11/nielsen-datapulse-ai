# Data Reliability Verification Evidence

Verified on 2026-12-13 (Asia/Kolkata) using the existing Python 3.13 environment
and isolated PostgreSQL 17 instance. All data is synthetic. This is an independent
portfolio implementation, not a Nielsen deployment or a performance benchmark.

## Results

- **165 backend tests passed, no skips**, including all existing backend tests.
- Ruff lint/format and strict mypy passed (59 backend source files).
- Alembic metadata comparison and complete downgrade/upgrade checks passed on the
  disposable database; the application head is 0006.
- Eight pure detectors have isolated breach, healthy boundary, custom-policy and
  missing/stale/disabled-evidence coverage. Configuration validation rejects unknown
  rules, negative thresholds and non-finite values.
- Real PostgreSQL tests verify coordinate idempotency, redacted schema evidence,
  cross-window duplicates, first-storage freshness, terminal-job missing identities,
  dataset corruption/unavailability and module-owned snapshot collection.
- Incident tests cover all eight persisted classifications/severities, concurrent
  identical evaluation, stale replay, condition clearing/recurrence, immutable
  history, atomic audit and rollback, and operator CLI collection/list/history.

The full suite command, from `apps/backend`, used:

```sh
DATAPULSE_TEST_DATABASE_URL='postgresql+psycopg://shaik@localhost:55434/datapulse_test_p04?host=/private/tmp/datapulse-p04-pg' DATAPULSE_ALLOW_TEST_RESET=1 .venv/bin/pytest -q --tb=short
.venv/bin/ruff check src alembic ../../tests
.venv/bin/ruff format --check src alembic ../../tests
.venv/bin/mypy src
```

The URL above names the disposable local test instance and contains no password.
Use your own explicitly disposable `datapulse_test_` database when reproducing.
The test fixture deliberately resets that database. Never point it at application
PostgreSQL or retained Kubernetes data.

## Synthetic failure demonstration

`tests/integration/backend/test_reliability_demo.py` exercises actual ingestion
validation, PostgreSQL receipts/delivery evidence, ETL jobs, snapshot collection,
rules, incident persistence and audit. Broker delivery coordinates and object I/O
are simulated; this phase does not claim a new live Kafka/MinIO compatibility run.

| Trigger | Expected incident classification | Severity |
| --- | --- | --- |
| Fresh heartbeat with lag 1001 | consumer_lag | warning |
| First stored receipt older than 300 seconds | pipeline_freshness | warning |
| ETL terminal validation failure | etl_failure | critical |
| Incoming schema version 2 | schema_drift | critical |
| Same identity delivered at a second coordinate | duplicate_records | warning |
| Manifest includes an absent identity | missing_records | critical |
| No unique receipts stored within the window | processing_throughput | warning |
| Corrupted published dataset bytes | dataset_completeness | critical |

All eight classes were persisted and checked. Repeating an identical evaluation
was ignored. Restoring consumer lag and original dataset bytes recorded `cleared`
events; incidents remained **open**, preserving the FR-13 verification gate.
No acknowledgement, remediation approval, execution or final resolution is claimed.

Run only this demonstration with the same disposable database environment:

```sh
.venv/bin/pytest ../../tests/integration/backend/test_reliability_demo.py -q -s
```

Fixture setup ages synthetic receipt/coverage timestamps to exercise time windows
without waiting or changing the system clock. It never mutates append-only delivery
history. Module fixtures reset the disposable database between suites.

## Corrections found during verification

- Adding the first-storage timestamp to an unfinished migration left an earlier
  disposable test schema behind. That test schema was reconciled; the subsequent
  full migration round-trip passed. No retained application data was changed.
- Unit and integration tests initially shared a module basename. The integration
  file was renamed; the final suite collected and passed normally.
- Final requirements review found that detector-only automatic resolution would
  bypass the planned verification lifecycle. A separate corrective commit replaced
  it with condition-cleared evidence and added atomic audit. Regression tests prove
  incidents stay open and audit failure rolls back all incident/event writes.

## Scope limits

No new runtime dependencies, frontend/API contract changes or independent business
services were introduced. Frontend/browser tests and Kubernetes rollout were not
rerun because this phase changes backend reliability behavior and database schema.
The existing Kubernetes node remained stopped. Migrations were verified on the
disposable instance; retained application environments still require an explicit
normal bootstrap/update before running this revision.

Invocation is explicit through the local CLI; no continuous scheduler, automatic
job discovery, pipeline catalogue, hosted authentication, retention automation or
performance guarantee is implied. Evidence collection failures remain unknown or
fail the command; they cannot create a false recovery. See the
[operator guide](../development/DATA_RELIABILITY.md) for configuration and limits.

After verification, the isolated PostgreSQL test instance was stopped. No application
cluster, retained application database, remote repository or cloud resource was
modified by the demonstration.
