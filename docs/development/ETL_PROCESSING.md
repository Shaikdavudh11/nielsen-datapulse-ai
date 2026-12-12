# Deterministic dataset processing

The existing telemetry module owns ingestion receipts, dataset jobs, transformation
and publication. The CLI, API and streaming consumer use the same backend package,
database and image. No additional service, scheduler, dependency or public mutation
endpoint is introduced. All inputs are fictional synthetic events.

## End-to-end demonstration

Use the [streaming guide](STREAMING_INFRASTRUCTURE.md) to initialise credentials and
build/start the stack. From the repository root:

```sh
python3 scripts/local_stack.py build
python3 scripts/local_stack.py up
python3 scripts/local_stack.py verify
```

Verification publishes 20 new events to Redpanda, waits for ingestion receipts and
MinIO artifacts, checks replay/DLQ/offset behavior, then submits a dataset job. It
retrieves the published dataset and verifies its digest, exact completeness, totals,
history and terminal replay. It prints the actual job ID and dataset key. Synthetic
data and job history remain in named volumes after shutdown.

## Explicit operator jobs

A manifest identifies 1–100 unique `(source_id,event_id)` pairs and a job UUID.
Submit only after ingestion has stored all required events. This example creates
an exact manifest from the same deterministic generator used by the producer:

```sh
dc() { docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml "$@"; }
dc exec -T api python -m datapulse.cli generate --count 20 --seed 7
dc exec -T api python -c 'from datetime import UTC, datetime; from uuid import uuid4; from datapulse.modules.simulation.public import generate_events; from datapulse.modules.telemetry.etl import DatasetRequest, EventRef; events=generate_events(20,7,datetime(2026,1,1,tzinfo=UTC)); print(DatasetRequest(job_id=uuid4(),events=[EventRef(source_id=e.source_id,event_id=e.event_id) for e in events]).model_dump_json())' > .local/etl-manifest.json
dc exec -T api python -m datapulse.etl_cli submit < .local/etl-manifest.json
```

Copy `job_id` from the manifest or submission output, then use it in place of
`JOB_UUID` below. Check `/health/consumer` and allow the input backlog to drain
before running the job. Broker acknowledgement alone does not mean storage is ready.

```sh
dc exec -T api python -m datapulse.etl_cli run JOB_UUID
dc exec -T api python -m datapulse.etl_cli show JOB_UUID
```

`run` executes one attempt. Exit 0 indicates success, 2 indicates Retrying, and 1
indicates Failed or a command error. For Retrying, run again after `available_at`;
three attempts are allowed, with 1/2-second delays. An active claim or a retry that
is not due exits with a safe explanation. There is no automatic scheduler in this
phase. A crashed Running job can be reclaimed with `run` after its 120-second lease
expires. Inspect dependency health before retrying. Completed/Failed jobs are
immutable through the service; correct invalid inputs and submit a **new job UUID**.

## Processing and publication contract

- Strict version-1 schemas reject extra fields, invalid types and unsupported
  versions. Input reads are capped at 64 KiB; manifests at 100 identities/64 KiB.
- Receipt digests must match validated event content. Missing receipts/artifacts,
  corrupt objects and identity mismatches fail permanently for this snapshot.
- Repeated source events are deduplicated during ingestion. Repeated manifest or
  transformation identities are rejected, preventing inflated aggregate counts.
- Version-1 transformation groups by source, content and UTC date, counting play,
  pause and complete events. Exact identity membership and aggregate totals are
  validated. Input order and wall-clock time do not alter output bytes.
- Version-1 enrichment assigns fictional video/audio format using even/odd numeric
  content IDs. This is a demonstration rule, not Nielsen research or methodology.
- Every claim/transition records state, attempt and timestamp in append-only
  PostgreSQL history. Failure details are controlled codes, never raw payloads or
  dependency exception strings. Each attempt checks a 60-second budget between
  bounded requests; this is not a hard process execution deadline.
- Upload occurs outside database transactions to
  `processed/datasets/<job-id>/<sha256>.json`. Only a Completed database record
  publishes its key/digest. A crash can leave an orphan object; replay writes the
  same bytes/key. No cross-store exactly-once guarantee is claimed.

Storage/dependency exceptions receive bounded retries. If PostgreSQL cannot record
a failure or completion, the persisted state and expiring claim govern recovery.
Operators cannot bypass claim tokens through this CLI. Runtime credentials can
append/read history but cannot update/delete it or administer storage.

No general dataset catalogue, automatic retention cleanup, continuous ETL schedule,
quality UI, hosted authorization, AI enrichment or performance SLA is included.
See [specification](../../specs/features/006-etl-processing.md) and
[verification evidence](../testing/ETL_PROCESSING.md).

Stop this project's stack while preserving its data:

```sh
python3 scripts/local_stack.py down
```
