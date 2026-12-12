# Synthetic Streaming Infrastructure Verification Record

Verified locally on 2026-12-12 using Docker Desktop on macOS arm64. One backend
image is reused by API, bootstrap, generator, consumer and verifier. PostgreSQL
17.7 and Redpanda 26.2.7 images are digest-pinned; MinIO is built from official
source revision `7aac2a2c5b7c882e68c1ce017d8256be2feea27f` with pinned base images.
Python clients are locked: confluent-kafka 2.16.2 and minio 7.2.20.

## Recorded evidence

| Check | Observed result |
| --- | --- |
| Full backend pytest suite with disposable PostgreSQL enabled | 70 passed; no skipped PostgreSQL cases |
| Ruff lint/format and strict mypy | Passed; 40 backend Python source files typed |
| Frontend `api:check` and `typecheck` | Passed; generated health contract matches backend |
| Compose configuration validation and image builds | Passed |
| Compose startup with health gates | PostgreSQL, Redpanda, MinIO, API and consumer healthy; bootstrap exited successfully |
| `python3 scripts/local_stack.py verify` | 20 new synthetic events delivered, processed, stored and retrieved |
| Replay of a delivered event | Same receipt and identical object bytes; no additional receipt |
| Malformed payload and conflicting same-ID event | Both observed in redacted DLQ; original object unchanged |
| Consumer offset checks | All input offsets committed after processing/DLQ acknowledgement |
| Live `/health/consumer` | HTTP 200, three assigned partitions, fresh heartbeat and zero lag observed |
| Object runtime permissions | Bucket creation denied with AccessDenied |
| PostgreSQL runtime permissions | CREATE privilege on public schema absent |
| `python3 scripts/verify_stack_lifecycle.py` | Full down/up preserved receipts, object hashes, topic log ends and committed offsets |

Unit tests additionally cover three-attempt bounded retries, transient recovery,
no input commit after storage or DLQ failure, redacted poison data, required schema
version/synthetic marker, bounded deterministic generation, stream receipt conflicts,
stale/unassigned health, and cleanup after an object-response read failure.

The existing PostgreSQL migration upgrade/downgrade/metadata tests include revision
0003 and both new telemetry tables. Migrations were also applied to the real Compose
database by bootstrap using separate privileged credentials.

## Limits and reproduction

Use [the operating guide](../development/STREAMING_INFRASTRUCTURE.md) for exact
commands. Verification records remain synthetic and persistent in named volumes;
credentials remain in ignored `.local/compose.env`. No existing Docker workload
was stopped or modified. The task's stack and separate PostgreSQL test cluster
were stopped after verification; no volumes were removed.

Apache Kafka itself was not run; compatibility is through its standard protocol
client. The local single-broker configuration does not prove high availability,
production throughput, hosted security, multi-consumer monitoring, or recovery
from an abrupt host/storage failure. No production performance claim is made.
MinIO's archived/source-only distribution is explicitly documented. No private
Nielsen dataset, cloud resource, AI provider or remediation action was used.
