# Deterministic ETL and dataset publication

The ETL processing feature adds bounded dataset jobs inside telemetry, the existing ingestion and
processing owner. Kafka ingestion, strict event validation, receipt deduplication
and the existing per-event artifacts remain compatible. No new business service.

## Implementation sequence

1. Specify and commit scope. Implement pure deterministic transformation,
   synthetic enrichment and completeness validation with unit tests; commit.
2. Add PostgreSQL processing jobs and append-only execution history, guarded state
   transitions, leases and durable bounded retries, with migration/integration tests;
   commit.
3. Wire dataset publication and CLI into the same backend image, verify synthetic
   production -> ingestion -> dataset storage against real infrastructure, document
   commands/results and commit locally. Do not push.

A job accepts an explicit unique manifest of 1–100 (source_id,event_id) identities.
Counts alone are insufficient: all identities must appear exactly once in stored
receipts and validated input objects. Missing records, corrupt objects, unexpected
identities, duplicate identities, and unsupported schemas fail deterministically.
An identical job submission under the same job UUID returns the existing job;
a different manifest under that UUID is a conflict. Missing inputs are a permanent
validation failure for this snapshot; submit a new job after ingestion completes.

Transformation version 1 normalises event timestamps to UTC, derives UTC event_date,
and emits sorted per-(source,content,date) play/pause/complete counts. Enrichment is
an explicitly fictional, versioned rule: content numeric ID modulo two determines
synthetic media format (video/audio). No external lookup, LLM, personal information,
randomness, current-time dependency or claimed Nielsen methodology is involved.
Completeness records expected/actual event totals and aggregation totals. Inputs
and groups are sorted, serialized canonically, and SHA-256 digested.

States are Pending, Running, Completed, Failed and Retrying (persisted lowercase).
Pending/Retrying -> Running occurs under a row lock; the claim increments attempt,
assigns a UUID fencing token and a 120-second lease. Running -> Completed follows
successful object upload; Running -> Retrying follows a transient failure before
attempt three, with durable 1/2-second delays. Permanent failure or exhausted
attempts -> Failed. Expired Running claims are recorded as abandoned before a new
claim. A stale token cannot finish or fail a newer attempt. Terminal jobs cannot be
rerun; create a new explicitly identified job. No automatic retry of arbitrary
business/infrastructure actions is introduced.

Jobs retain creation/start/finish timestamps, manifest, attempt count, retry time,
lease and output key/digest. Every transition and controlled failure code is stored
in append-only history in the same transaction. Each attempt has a 60-second work
budget checked between bounded object requests. No database transaction is held
during object I/O. Runtime credentials cannot update/delete history. Stored input
payloads and exception messages are not copied into history.

Publication writes one content-addressed JSON dataset under processed/datasets/,
then atomically records its key/digest and Completed state. Database completion is
the publication authority, not object existence. Crashes may leave orphan objects;
replays produce the same bytes/key. No exactly-once cross-store guarantee or general
catalog Dataset registry is claimed; this is processing-owned output metadata.

Verification: deterministic counts/enrichment/UTC boundaries; missing/duplicate/
corrupt input rejection; all states, failure/retry history, idempotent submission,
lease expiry/fencing and retry exhaustion on PostgreSQL; publication ordering and
storage failure; full live synthetic event-to-dataset demonstration. Existing
streaming acceptance must still pass. All tests use synthetic data.

Implementation verified: 92 backend tests passed with disposable PostgreSQL; the
live 20-event Redpanda -> ingestion -> MinIO dataset demonstration passed. See
[verification evidence](../../docs/testing/ETL_PROCESSING.md) for commands, scope,
failure injection and limits. The [operator guide](../../docs/development/ETL_PROCESSING.md)
documents explicit scheduling/recovery and publication behavior.
