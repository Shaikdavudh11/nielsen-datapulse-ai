# Local Kubernetes and observability

The Kubernetes observability feature implements NFR-08/NFR-12 and the local Kubernetes subset of FR-18.
This remains one modular monolith: frontend, API and a same-image consumer process;
PostgreSQL, Redpanda, MinIO, Prometheus, Grafana and Loki are infrastructure.
No AWS, hosted exposure, application authorization or new business service.

## Plan and dependencies

1. Specify scope before code; commit locally.
2. Add bounded Prometheus metrics and OpenTelemetry logs/traces to the backend,
   including durable ETL/ingestion observations; test and commit.
3. Add a standalone frontend image, dedicated single-node kind cluster, namespaced
   Kubernetes workloads, runtime/bootstrap Secrets, staged startup and checks;
   verify and commit.
4. Provision Prometheus rules, Loki and Grafana dashboards; demonstrate application
   metrics/logs, resource metrics and controlled failure/recovery; document and commit.

Live deployment is gated on available machine capacity. This 16 GiB Mac currently
uses about 6.8 GiB swap; Docker has 7.75 GiB and unrelated clusters use about 4.8 GiB.
Do not stop those projects without approval. Ask to stop/restore their node containers
or defer live acceptance; continue independent implementation and tests meanwhile.

## Runtime and security

Use kind with a separate ignored kubeconfig, explicit cluster name/context, one node,
no host-wide context change, and namespace `datapulse`. Apply dependencies first,
wait for health, run a same-image bootstrap Job, then API/consumer/frontend, then
monitoring. Use fixed image versions/digests and pinned dependency lockfiles. Never
apply manifests to the user's current cluster implicitly. Reuse the pinned source
MinIO image and existing migrations. PVC data survives workload restarts; kind
cluster deletion destroys local storage and is never implicit cleanup.

Services are ClusterIP only; UI access uses loopback port-forwards. Generate random
Secrets locally and apply via stdin without printing them; do not commit values.
Runtime pods do not receive owner credentials. Disable service account mounting
except Prometheus, whose read-only role accesses node discovery and node metrics.
Do not grant node proxy, secrets, exec or mutation permissions. Kubelet metrics TLS
must be verified against its local public certificate rather than skipping checks.
All workloads need requests/limits, liveness/readiness, explicit PVC size requests,
non-root where supported, dropped capabilities and no privilege escalation.

Single replica data stores use Recreate deployment strategy with PVCs; this is a
local exercise, not high availability. API liveness stays dependency-independent;
readiness checks database/schema. Consumer liveness checks process execution while
readiness checks fresh assigned heartbeat. No restart storm on database outage.
Local network isolation uses a dedicated cluster and private ClusterIP services;
kind's default CNI does not enforce NetworkPolicy. Hosted isolation remains deferred.
Kind local-path PVC sizes are not enforced disk quotas; monitoring retention and
host capacity checks bound the local demonstration operationally.

## Signals and cardinality

- API request counts/errors and latency histogram by route template, bounded method
  and status; unknown paths share `unmatched`. No query strings, headers or IDs in labels.
- Durable stored receipt count provides ingestion throughput; consumer counters,
  lag and heartbeat age indicate stream processing and rejections. Stale/unknown
  lag is absent, not falsely zero. Report database collection availability separately.
- Job counts by five states, terminal failed job count, and duration histogram of
  the final completed attempt (started_at to finished_at). Job IDs never label metrics.
  These are bounded aggregate queries for the local fixture, not unbounded per-job series.
- CPU cores/rate and memory working-set from kubelet cAdvisor, scoped to this namespace.
- OpenTelemetry instruments request spans and correlated allowlisted JSON logs.
  OTLP logs go directly to Loki's native endpoint to avoid an extra collector process.
  Completed span summaries are exported as correlated logs, not a searchable trace
  backend. No Tempo/Jaeger or distributed trace-storage claim is introduced.
- Logs contain controlled events and identifiers only; no raw exception strings,
  bodies, tokens or arbitrary record extras. Export queues/timeouts are bounded.
  Disabled telemetry has no network exporter. Observability failure cannot fail requests.

Prometheus scrapes every 10 seconds with bounded timeout and local retention.
Alerts distinguish API target failure, unhealthy/stale consumer, failed ETL jobs,
HTTP 5xx and domain collection failure. Grafana provisions metrics and Loki sources,
with panels for rates/errors/p95, resource use, lag/freshness, throughput, ETL duration,
job states/failures, target availability, alerts and correlated logs. Missing data
must remain visible. Grafana credentials are generated, never fixed default passwords.

## Acceptance and limits

Tests cover cardinality/redaction, successful and failed requests, DB unavailable
scrapes, real durable observations, trace/log correlation and unchanged contracts.
Validate manifests/configuration and Prometheus rules. Build images sequentially.
On the dedicated local cluster, generate synthetic events and run existing ETL
verification; query actual Prometheus series and Loki records and provisioned Grafana
panels. Temporarily scale only this synthetic consumer to zero, observe its alert,
restore in finally, and verify recovery. No failure test targets another namespace.
Record actual test results and resource observations; do not claim SLA/load benchmarks.
Stop only this task's cluster after verification, retain its volumes, and restore
any unrelated containers stopped with approval. Never push; commit each feature.

## Primary references

- [kind isolated kubeconfig and images](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [OpenTelemetry Python exporters](https://opentelemetry.io/docs/languages/python/exporters/)
- [Loki native OTLP ingestion](https://grafana.com/docs/loki/latest/send-data/otel/)
- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)

## Verified implementation

Completed with 97 backend tests, 33 frontend tests, eight infrastructure tests,
Prometheus rule tests and Loki configuration validation. The live dedicated cluster
demonstrated all requested signals, healthy Grafana data sources, synthetic ETL and
consumer failure alerts, consumer recovery and dataset/history persistence across
a node restart. See [evidence and limitations](../../docs/testing/KUBERNETES_OBSERVABILITY.md)
and the [operator guide](../../docs/development/LOCAL_KUBERNETES.md).
