# ETL Processing Verification

Verified locally on 2026-12-12. The backend suite passed **92 tests** with a real,
disposable PostgreSQL 17 database; no tests were skipped. Ruff lint/format checks
passed, and strict mypy passed for 45 source files. No frontend code or HTTP
contract changed; frontend/browser tests were not rerun for this backend feature.

## Automated coverage

Run from `apps/backend`, replacing the URL with a disposable database whose name
begins `datapulse_test_`. The reset flag is mandatory because the fixture exercises
Alembic downgrade/upgrade; never use the persistent Compose application database.

```sh
DATAPULSE_TEST_DATABASE_URL='postgresql+psycopg://USER:PASSWORD@localhost:5432/datapulse_test_etl' DATAPULSE_ALLOW_TEST_RESET=1 .venv/bin/pytest -q
.venv/bin/ruff check src ../../tests
.venv/bin/ruff format --check src ../../tests
.venv/bin/mypy src
```

The recorded run used the isolated local PostgreSQL Unix socket on port 55434.
Integration coverage includes migrations and metadata agreement, all five states,
history immutability, retry timing/exhaustion, concurrent claims, expired leases,
stale-token rejection and submit/run/show CLI behavior.

ETL tests cover deterministic ordering/counts/enrichment, UTC date boundaries,
bounded/unique manifests, missing/duplicate/unexpected identities, corrupt objects,
digest/schema mismatch, upload outage/recovery and the work budget. Storage failures
are injected while state transitions use real PostgreSQL. A simulated crash after
upload proves that the database remains unpublished until recovery, and that a
reclaimed attempt writes identical bytes/key. The adapter size-limit test verifies
bounded reads and response cleanup.

## Live Compose demonstration

The shared backend image was rebuilt and the existing persistent stack upgraded
through migration `0004`. All Compose health checks passed. Running the real
`datapulse.verify_stream` command inside the runtime API container confirmed:

- 20 newly generated synthetic events delivered through Redpanda and stored as
  processed MinIO objects, with PostgreSQL receipts.
- Duplicate replay preserved objects; malformed and conflicting events reached
  the redacted DLQ; consumer offsets caught up and health was current.
- One dataset completed with expected=actual=aggregated=20, verified object digest,
  Pending -> Running -> Completed history and unchanged terminal replay.
- Runtime credentials could not create a bucket. A separate read-only privilege
  check confirmed history SELECT/INSERT, denied UPDATE/DELETE, and job UPDATE.
- The operator `show` command retrieved the completed job and persisted history.

Recorded synthetic job: `4ee5872e-6dc0-4b0a-8b3b-d5cf4a093665`.
Dataset SHA-256:
`8840ed2d0c72941c71ff48d60ce04fa50036d657ad6657cfc466ee6aff24aa27`.
The key is `processed/datasets/<job-id>/<sha256>.json`. This record identifies a
local test artifact, not a performance measurement or a portable fixture identity.

Reproduce with [the ETL guide](../development/ETL_PROCESSING.md). Each verification
run intentionally creates fresh synthetic events and a job. Existing unrelated
containers and named volumes were not reset. PostgreSQL/MinIO outage classification
and crash windows use controlled integration faults; no destructive infrastructure
failure injection or production throughput/SLA validation is claimed.
