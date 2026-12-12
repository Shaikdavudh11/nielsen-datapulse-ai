# Staged local Kubernetes

This is an independent synthetic portfolio environment. It reuses the one backend
application for the API, streaming consumer, bootstrap and ETL commands. All
infrastructure is local; nothing is pushed or deployed to AWS.

## Capacity and prerequisites

Install Docker, kind, kubectl and Python 3. The verified tools on this machine are
kind 0.32.0 and kubectl 1.36.1. The node image pins Kubernetes 1.36.1. The renderer
pins supporting images by digest and local application images by release tag.
Review image/source licenses separately; the repository license remains undecided.

This Mac has 16 GiB RAM and Docker has about 7.75 GiB. At initial inspection,
unrelated local clusters used about 4.8 GiB and host swap usage was about 6.8 GiB.
The `create` command therefore refuses while other kind nodes are running. Stopping
another project requires owner approval under AGENTS.md. Record which containers
were running before an approved pause, and restore exactly those afterward. This
project's tooling never stops or deletes another cluster. During this session those
unrelated nodes later stopped through an external action; no assistant command
stopped them. A fresh capacity check reported 39% memory available, permitting
the isolated deployment without interrupting or restarting those projects.

The nine Deployments request about 1.44 GiB and declare a combined 4.125 GiB memory
limit; the control plane and transient bootstrap add overhead. Builds run
sequentially. The build command requires kind nodes to be stopped to reserve memory.
Observe actual Docker memory/CPU between stages. Do not increase limits
or run Compose alongside Kubernetes to work around pressure without reviewing capacity.

## Prepare and deploy in stages

Run from the repository root, after reviewing
[the specification](../../specs/features/007-kubernetes-observability.md):

```sh
python3 scripts/local_kubernetes.py init
python3 scripts/local_kubernetes.py build
python3 scripts/local_kubernetes.py create
python3 scripts/local_kubernetes.py cache
python3 scripts/local_kubernetes.py core
python3 scripts/local_kubernetes.py bootstrap
python3 scripts/local_kubernetes.py application
python3 scripts/local_kubernetes.py monitoring
python3 scripts/local_kubernetes.py status
```

`init` creates random credentials in ignored `.local/kubernetes-secrets.json` with
mode 0600. Preserve it across restarts. Secrets are applied via stdin without being
printed or written to tracked manifests. Bootstrap alone receives database-owner
and MinIO-administrator credentials. Runtime credentials retain least-privilege grants.

`create` uses dedicated `.local/kubeconfig.nielsen` and context
`kind-nielsen-datapulse`, leaving the user's normal current context unchanged.
It loads local application/MinIO images. `cache` preloads supporting images one at a
time, importing only the node architecture with fully qualified OCI references.
This avoids kind’s all-platform import failure with partially cached multi-platform
images and avoids duplicate registry pulls during readiness checks. `core` creates PostgreSQL, Redpanda and
MinIO with PVCs and waits for rollout health. `bootstrap` runs migrations/grants/topic
setup as a Job; rerunning replaces only a finished bootstrap Job. `application`
starts the API, same-image consumer and standalone frontend. `monitoring` starts
Prometheus, Loki and Grafana. A failed stage stops immediately for inspection.

The declarative source is `scripts/kubernetes_manifests.py`. It renders standard
Kubernetes JSON Lists using Python's standard library, avoiding another templating
runtime. Review any stage without accessing a cluster:

```sh
python3 scripts/kubernetes_manifests.py application
python3 scripts/kubernetes_manifests.py monitoring
```

Every application/infrastructure Deployment has requests, limits and
startup/liveness/readiness probes. API readiness checks the database; liveness does
not. Consumer readiness checks its heartbeat; liveness checks its process, avoiding
dependency-induced restart loops. Single-replica PVC workloads use Recreate, so
upgrades include downtime. Pods run non-root, drop capabilities and disable privilege
escalation. Only Prometheus mounts a service-account token; its role cannot read
Secrets, execute commands or mutate workloads.

An internal `api-metrics` Service publishes not-ready endpoints so Prometheus can
still collect `domain_collection_up=0` when database readiness fails. Normal API
traffic uses the readiness-gated `api` Service. This distinguishes dependency
collection failures from an unreachable API process.

## Access

Services are private ClusterIP. Open separate terminals for loopback forwarding:

```sh
kubectl --kubeconfig .local/kubeconfig.nielsen --context kind-nielsen-datapulse -n datapulse port-forward --address 127.0.0.1 svc/api 18000:8000
kubectl --kubeconfig .local/kubeconfig.nielsen --context kind-nielsen-datapulse -n datapulse port-forward --address 127.0.0.1 svc/frontend 13000:3000
kubectl --kubeconfig .local/kubeconfig.nielsen --context kind-nielsen-datapulse -n datapulse port-forward --address 127.0.0.1 svc/grafana 13001:3000
```

Frontend: `http://127.0.0.1:13000`; Grafana: `http://127.0.0.1:13001`.
These are configured access addresses, not evidence that deployment has succeeded.
Grafana username is `datapulse-admin`; read its generated password locally from the
ignored credentials file's `grafana` field. The provisioned dashboard is **DataPulse —
Local reliability** in folder **DataPulse**. No anonymous access is enabled.

The frontend build embeds API origin `http://127.0.0.1:18000`; rebuild with a reviewed
build argument and matching CORS configuration if changing ports. No Kubernetes DNS
name is exposed as a browser API URL.

## Verification and controlled failure

```sh
python3 scripts/verify_kubernetes.py
python3 scripts/verify_kubernetes.py --inject-failures
```

The check runs the real synthetic stream/ETL fixture, queries CPU/memory and domain
metrics, retrieves trace-correlated Loki logs and the Grafana dashboard. The explicit
failure flag seeds one incomplete synthetic ETL snapshot and checks its failed-job
alert. This failed snapshot remains in history. It also scales only this cluster's
synthetic consumer to zero, checks the 503
probe response and firing alert, then restores its replica in `finally` and verifies
recovery. If the verifier is forcibly killed, restore that consumer explicitly with
`kubectl --kubeconfig .local/kubeconfig.nielsen --context kind-nielsen-datapulse -n datapulse scale deployment/consumer --replicas=1`.
No unrelated workload is a failure target. Alerting is local Prometheus evaluation;
no notification messages or Alertmanager integration are configured.

Prometheus scrapes every 10 seconds, retains six hours/512 MB, and verifies kubelet
TLS against its public certificate captured from this dedicated node. Refresh the
monitoring stage after kubelet certificate rotation. CPU is measured in cores;
memory is working set. OpenTelemetry sends sanitized logs to Loki, which retains
24 hours. Correlated span summaries are logs, not a full trace-store UI. Historical
failed-job alerts remain active while failed snapshots exist. Missing/stale values
are not silently converted to healthy zeroes.

## Stop and resume without deleting data

```sh
python3 scripts/local_kubernetes.py stop
python3 scripts/local_kubernetes.py start
python3 scripts/local_kubernetes.py status
```

These commands target only `nielsen-datapulse-control-plane`. They do not delete its
container, cluster or PVCs. Stop port-forwards separately. `start` applies the same
capacity gate and waits for the API server and node; the verifier then waits for
workload readiness. Deleting the kind cluster destroys its local storage;
there is deliberately no deletion command in this wrapper.

PVC sizes are allocation requests: kind's local-path storage does not enforce
filesystem quotas. Monitor host disk capacity; this is not backup/restore or disaster
recovery. Kind's default CNI does not enforce NetworkPolicy. The dedicated cluster,
private Services and loopback forwarding provide local separation, not hosted
multi-tenant security or high availability. Loki itself has no authentication and
must remain private. See [observability contracts](OBSERVABILITY.md).
