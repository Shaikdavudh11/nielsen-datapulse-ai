# ADR-0003: Staged local Kubernetes and bounded observability

Status: accepted for local Kubernetes observability, specified before implementation in
[Kubernetes observability feature](../../specs/features/007-kubernetes-observability.md).

Use a dedicated single-node kind cluster and isolated kubeconfig. Deploy dependency,
bootstrap, application and monitoring stages explicitly, with health gates and a
resource budget. Reuse the backend image for its API, consumer, bootstrap and CLI
process modes. Supporting systems do not become business microservices.

Prometheus collects bounded HTTP labels and durable telemetry aggregates from the
backend; short-lived ETL processes remain visible after exit. Kubelet/cAdvisor
supplies whole-container CPU and memory through verified TLS and a read-only
`nodes/metrics` permission. An internal metrics Service includes unready endpoints
so dependency failure remains observable when normal API readiness closes traffic.

OpenTelemetry exports allowlisted JSON logs directly to Loki's native OTLP endpoint.
Request/ETL spans add correlated log summaries. A collector and a separate trace
store are deferred because neither is needed for this bounded local acceptance
exercise. Loki is not presented as a distributed trace backend. Grafana provisions
metrics/log sources and a versioned reliability dashboard; no credentials are
embedded in configuration or image layers.

A full Helm monitoring bundle would introduce additional operators/exporters and
resource overhead. A shared existing cluster would widen the failure-test boundary.
Instead, standard Kubernetes objects are rendered with Python's standard library,
with offline security/budget tests and explicit target names. Cached supporting
images are imported for the node architecture with fully qualified repository
names, avoiding incomplete multi-platform archive imports.

Consequences: no high availability, no automatic notification delivery, no enforced
NetworkPolicy under the default kind CNI, and no PVC filesystem quota guarantee.
Services are private and access uses loopback forwarding. Prometheus/Loki retention,
resource limits, staged startup and measured host capacity constrain the exercise.
Persistent datasets and job records remain authoritative; observability can be
missing and cannot silently indicate health. Cluster deletion is never automatic.
