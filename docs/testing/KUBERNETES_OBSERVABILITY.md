# Kubernetes Observability Verification Evidence

Verified locally on 2026-12-12 (UTC), on an Apple ARM64 Mac with 16 GiB RAM,
Docker Desktop allocation about 7.75 GiB, kind 0.32.0 and Kubernetes 1.36.1.
This is a synthetic local exercise, not a Nielsen system or a performance/SLA study.

## Automated checks

- Backend: **97 tests passed**, including real disposable PostgreSQL integration;
  no skipped tests in the recorded full run. Ruff/format and strict mypy passed.
- Frontend: **33 tests passed**, lint/type checks and generated OpenAPI contract
  check passed. The standalone container production build passed.
- Infrastructure: **8 offline tests passed** covering scoped credentials/RBAC,
  private Services, non-root/probes/resource limits, shared backend image, capacity
  refusal, correct architecture-qualified image imports, missing-data dashboard
  behavior, prerequisite health gates and the separate not-ready metrics endpoint.
- Prometheus: `promtool test rules alerts.test.yaml` passed, including consumer
  firing/recovery and collection-failure separation.
- Loki: the pinned image's `-verify-config=true` check passed.

Commands, from the repository root unless noted:

```sh
python3 -m unittest discover -s tests/unit/infrastructure -v
python3 scripts/verify_kubernetes.py --inject-failures
```

For backend tests, use `.venv/bin/pytest` from `apps/backend` with a
`datapulse_test_` database URL and `DATAPULSE_ALLOW_TEST_RESET=1` as documented in
[ETL verification](ETL_PROCESSING.md). Never target the Kubernetes application
PostgreSQL database with the destructive migration test fixture.

## Live acceptance

The isolated `kind-nielsen-datapulse` cluster used its own ignored kubeconfig;
the user's normal current context remained `kind-sentinel`. Dependencies were
health-gated before bootstrap, then application workloads, then monitoring.
Nine Deployments became ready, bootstrap completed, and six PVCs bound.
Runtime and bootstrap Secrets were generated locally, not committed or printed.

The live verifier confirmed:

1. Frontend HTTP response, API database readiness and the configured browser-origin
   CORS response. Existing frontend browser interaction tests were not rerun.
2. Twenty new synthetic events delivered through Redpanda, PostgreSQL receipts and
   MinIO objects; replay preserved objects, two rejected events reached the redacted
   DLQ, offsets caught up and the consumer was healthy.
3. ETL published a dataset with exact expected/actual/aggregated count 20 and verified
   SHA-256, terminal replay and Pending -> Running -> Completed history.
4. Prometheus returned request latency/counts, durable throughput/job-duration,
   consumer health/lag, container CPU rate and memory working-set series. All four
   scrape targets were healthy, including kubelet with certificate verification.
5. Loki returned JSON application records with request and trace identifiers.
   Grafana returned the provisioned 18-panel dashboard, both data-source health
   checks succeeded, and every panel's PromQL expression executed successfully.
6. An incomplete synthetic ETL manifest became Failed and fired `DataPulseETLFailed`.
   The snapshot remains in execution history; its historical warning is intentional.
7. Scaling only the synthetic consumer to zero caused a health-check 503, HTTP error
   metrics, absent stale lag and a firing `DataPulseConsumerUnavailable` alert.
   Restoring its replica returned health to 1 and resolved the consumer alert.
   A separate query also confirmed `DataPulseHTTPFailures` fired.

Recorded completed dataset job: `0fcb1295-c318-4a98-9633-43f7308fe047`.
Digest: `6e0a9d80e9709751b7338c888cd4ccea37e483bb873541cfd71e7a8c0b30ae16`.
These identify a local test artifact, not a portable dataset fixture.

A controlled stop/start of the dedicated node returned all nine workload pods to
Ready. Read-only verification confirmed the completed job, its exact execution
history and the same dataset bytes/digest survived the restart.

After verification, the dedicated DataPulse node and disposable PostgreSQL test
instance were stopped to release memory. The node container and application data
were retained; the user's current Kubernetes context remained unchanged.

A post-recovery Docker snapshot reported **2.255 GiB** for the whole kind node,
including the control plane and nine workloads; host memory-pressure output showed
38% available. This is one observed snapshot, not peak memory, a sizing guarantee
or a benchmark. The declared Deployment limits sum to 4.125 GiB, plus control-plane
and transient bootstrap overhead.

## Issues found and corrected

- The isolated PostgreSQL test instance initially used its default socket; restarting
  it with the documented private socket/port resolved integration setup errors.
- Generic kind loading of partially cached multi-platform images failed. An initial
  manual import also created malformed containerd aliases. Those task-created cache
  entries were removed, and only this dedicated node's containerd was restarted to
  clear stale metadata. The committed `cache` command uses the node architecture
  and fully qualified repository names; its regression test passes.
- An early verifier opened a Grafana tunnel before readiness and timed out. It now
  waits for Deployment rollout before creating each port-forward; the rerun passed.
- HTTP error counters now establish zero baselines for documented routes, so the
  first observed 500/503 can trigger rate-based alerts. Regression tests and the
  observed HTTP failure alert validate the correction.

The five unrelated cluster nodes were initially running, then stopped through an
external action during implementation. No assistant command stopped or restarted
them. Deployment proceeded only after a new capacity check showed 39% memory
available and no other running kind nodes. The dedicated capacity gate remains.

No cloud deployment, destructive database reset of application data, remote push,
production benchmark, external alert notification or full trace-store capability
is claimed. See the [operator guide](../development/LOCAL_KUBERNETES.md) for safe
startup, access, failure injection, shutdown and remaining local-only limitations.
