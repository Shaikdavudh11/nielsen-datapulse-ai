# Observability contracts

Enable the private Prometheus endpoint with `DATAPULSE_METRICS_ENABLED=true`.
It is disabled by default and excluded from the public OpenAPI contract. In local
Kubernetes only internal Prometheus should scrape it; do not publish it to the Internet.

`DATAPULSE_OTLP_LOGS_ENDPOINT=http://loki:3100/otlp/v1/logs` enables bounded asynchronous
OpenTelemetry log export. URLs with credentials, query strings or the wrong path
are rejected. Without this setting, no network exporter runs. Existing JSON stderr
logging remains available. Kubernetes uses INFO so request and lifecycle events are
visible. Queue capacity is 512 records, batch size 64, exporter timeout two seconds;
telemetry may be dropped during outages and never becomes workflow authority.

Request spans produce `trace.completed` log summaries. Request and ETL CLI logs
carry trace/span identifiers; arbitrary record extras, exception text, request
bodies, headers and query strings are not exported. Loki stores correlated logs,
not a full distributed trace backend. The existing `request_id` remains available.
Consumer startup/shutdown/failure and ETL start/result events are logged as controlled
strings. Job IDs appear only in logs/history, never metric labels.

| Signal | Metric / semantics |
| --- | --- |
| Request rate/errors | `datapulse_http_requests_total{route,method,status}`; 5xx identifies server failures |
| Latency | `datapulse_http_duration_seconds`; seconds, route template and bounded method |
| Stored throughput | `datapulse_events_stored_total`; durable receipt count, rate over time |
| ETL state/failures | `datapulse_jobs{state}`, `datapulse_jobs_failed_total`; persisted job counts |
| ETL duration | `datapulse_etl_duration_seconds`; final completed attempt only, excludes retry waiting and failed attempts |
| Consumer results | `datapulse_consumer_processed_total`, `datapulse_consumer_rejected_total`; current process counters reset on restart |
| Consumer lag/health | `datapulse_consumer_lag`, `datapulse_consumer_healthy`; stale or unknown lag is omitted |
| Freshness | `datapulse_consumer_heartbeat_seconds`, `datapulse_collected_at_seconds`; Unix timestamps |
| Collection failure | `datapulse_domain_collection_up=0`; domain series omitted, never replaced with healthy zeroes |

Documented API routes initialise 500/503 counters to zero before serving requests. This
gives Prometheus a baseline to detect the first observed failure with `increase`,
instead of silently missing a new error series whose first sample is already one.

CPU and memory come from Kubernetes kubelet/cAdvisor, rather than pretending Python
process memory is whole-workload utilisation. Domain metrics use bounded aggregate
queries over local synthetic tables. Retention deletes or a new database may reset
durable counters. Aggregate queries need a different collection strategy before
large production datasets; no scalability measurement is claimed.

Initial verification: 97 backend tests passed with disposable PostgreSQL, including
redaction/cardinality, 5xx counting, trace correlation, disabled metrics, collection
failure and persisted short-lived ETL jobs. Ruff and strict mypy passed. The initial
PostgreSQL invocation used the wrong socket; correcting the isolated cluster's start
options resolved that environment error. Live Kubernetes acceptance is recorded
separately after deployment.

References: [OpenTelemetry exporters](https://opentelemetry.io/docs/languages/python/exporters/)
and [Loki native OTLP](https://grafana.com/docs/loki/latest/send-data/otel/).
