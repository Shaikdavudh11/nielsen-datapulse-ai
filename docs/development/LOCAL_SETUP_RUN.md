# Local Setup And Run Guide

This guide explains how to run Nielsen DataPulse AI on a local development machine.
It covers the quick frontend/backend loop, the full synthetic data stack, local
operator demos, tests, and safe shutdown.

The project is a modular monolith. The API, consumer, ETL commands, reliability
commands, investigation commands, and root cause analysis commands all reuse the
same backend application package. Docker Compose and Kubernetes run supporting
infrastructure only.

## What You Can Run Locally

| Mode                      | Use it for                                                               | Runs                                                      |
| ------------------------- | ------------------------------------------------------------------------ | --------------------------------------------------------- |
| Quick application mode    | Frontend/backend UI development and API health checks                    | FastAPI from source, Next.js from source                  |
| Full synthetic stack      | Kafka ingestion, PostgreSQL, MinIO, ETL, reliability, investigation data | Docker Compose API, consumer, PostgreSQL, Redpanda, MinIO |
| Local Kubernetes exercise | Staged workload deployment and observability dashboards                  | kind, Prometheus, Grafana, Loki, application workloads    |
| Pure RCA demo             | Root cause ranking without database or infrastructure                    | Python module only                                        |

Start with the full synthetic stack if your goal is to see the main platform
workflow. Start with quick application mode if you only want to work on UI/API
foundation behavior.

## Prerequisites

Install these tools:

- Git.
- Python 3.13.
- `uv` for backend dependency management.
- Node.js 22.14 or newer and npm. The repository records `.node-version` as the
  local preferred version.
- Docker Desktop or Docker Engine with Compose.
- Optional for Kubernetes: `kind` and `kubectl`.

Useful port expectations:

| Port      | Used by                                  |
| --------- | ---------------------------------------- |
| `3000`  | Local Next.js development server         |
| `8000`  | Local FastAPI source server              |
| `18000` | Compose FastAPI API                      |
| `19092` | Compose Redpanda external Kafka listener |
| `13000` | Kubernetes frontend port-forward         |
| `13001` | Kubernetes Grafana port-forward          |

## Clone And Inspect

From the repository root:

```sh
git status --short
```

The working tree should be clean before you begin local setup. Do not commit
generated credentials or local environment files.

## Option A: Run The Full Synthetic Stack

This is the recommended path to experience the implemented DataOps workflow.

From the repository root:

```sh
python3 scripts/local_stack.py init
python3 scripts/local_stack.py build
python3 scripts/local_stack.py up
python3 scripts/local_stack.py status
```

What these commands do:

- `init` creates ignored local credentials in `.local/compose.env`.
- `build` builds the backend and MinIO images.
- `up` starts PostgreSQL, Redpanda, MinIO, bootstrap, API, and the backend consumer.
- `status` shows only this Compose project's containers.

The Compose API and interactive API documentation are available at:

```text
http://127.0.0.1:18000
http://127.0.0.1:18000/docs          # Swagger UI
http://127.0.0.1:18000/redoc         # ReDoc API Reference
http://127.0.0.1:18000/openapi.json  # OpenAPI 3.1 JSON schema
```

Check API health:

```sh
curl http://127.0.0.1:18000/api/v1/health
curl http://127.0.0.1:18000/health/database
curl http://127.0.0.1:18000/health/consumer
```

Generate synthetic events and verify the stream, storage, ETL, DLQ, offsets, and
published dataset behavior:

```sh
python3 scripts/local_stack.py generate
python3 scripts/local_stack.py verify
```

The verification command intentionally leaves synthetic records, receipts, objects,
jobs, and history in the local persistent volumes.

## Run The Frontend Against Compose

Open a second terminal:

```sh
cd apps/frontend
npm ci
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:18000 npm run dev
```

Open:

```text
http://127.0.0.1:3000
```

The dashboard surfaces the full platform workspace across `/`, `/workbench`,
`/pipelines`, `/investigations`, `/recovery`, `/reports`, `/evaluations`,
`/platform`, and `/system`, combining runtime live-stack probes
(`Live Local Stack` vs `Standalone Demo` badges with PostgreSQL receipt, ETL
job, and MinIO object counts) with deterministic local simulations, real-time
SSE telemetry charts, interactive blast-radius triage, bounded MCP prompt-injection
testing, and explicitly disclosed simulated FinOps estimates.

## Run Reliability Evaluation

Use the backend inside the Compose API container so it has the configured database,
Kafka, and object storage settings:

```sh
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.reliability_cli evaluate
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.reliability_cli list --status open --limit 20
```

If an incident exists, inspect its history:

```sh
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.reliability_cli history INCIDENT_UUID
```

Replace `INCIDENT_UUID` with the incident ID returned by the list command.

## Run Investigation And Root Cause Analysis

Initialize the default six-node dependency graph:

```sh
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.investigation_cli graph-init
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.investigation_cli graph-show --version 1
```

Ask a bounded investigation question for an incident:

```sh
printf '%s' 'Why did this pipeline fail and what evidence supports it?' | docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.investigation_cli ask INCIDENT_UUID
```

Run deterministic temporal root cause analysis:

```sh
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.investigation_cli analyze INCIDENT_UUID --graph-version 1
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.investigation_cli list --incident-id INCIDENT_UUID
docker compose --project-name nielsen-datapulse-ai --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec -T api python -m datapulse.investigation_cli show INVESTIGATION_UUID
```

Replace `INVESTIGATION_UUID` with the ID returned by `ask`, `analyze`, or `list`.

## Run The Pure Root Cause Demo

This demo does not need Docker, PostgreSQL, Kafka, MinIO, or Kubernetes. It runs
fixed synthetic scenarios directly from the backend package.

```sh
cd apps/backend
uv sync --frozen
uv run python -m datapulse.root_cause_demo
uv run python -m datapulse.root_cause_demo --full
```

The demo covers consumer OOM, consumer image-pull failure, and broker scheduling
failure scenarios. Results are hypotheses ranked from synthetic evidence.

## Option B: Run Frontend And Backend From Source

Use this mode when you want a lightweight UI/API development loop without the
full streaming stack.

Terminal 1:

```sh
cd apps/backend
uv sync --frozen
uv run uvicorn datapulse.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Terminal 2 (dev mode, compiles routes on first visit):

```sh
cd apps/frontend
npm ci
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run dev
```

Or run the pre-compiled production frontend for instant page loads:

```sh
cd apps/frontend
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run build
npm start -- --port 3000
```

Open:

```text
http://127.0.0.1:3000
```

Useful backend & API documentation URLs:

```text
http://127.0.0.1:8000/docs          # Swagger UI (interactive API explorer)
http://127.0.0.1:8000/redoc         # ReDoc (clean developer reference)
http://127.0.0.1:8000/openapi.json  # OpenAPI 3.1 JSON schema
http://127.0.0.1:8000/api/v1/health
http://127.0.0.1:8000/health/live
http://127.0.0.1:8000/health/ready
```

This mode does not start PostgreSQL, Redpanda, MinIO, the consumer, or the ETL
pipeline. Database-dependent probes require `DATAPULSE_DATABASE_URL`.

## Option C: Run Local Kubernetes And Observability

Use this only after the Compose workflow is clear. It creates a dedicated local
kind cluster for this project.

From the repository root:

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

Open port-forwards in separate terminals:

```sh
kubectl --kubeconfig .local/kubeconfig.nielsen --context kind-nielsen-datapulse -n datapulse port-forward --address 127.0.0.1 svc/api 18000:8000
kubectl --kubeconfig .local/kubeconfig.nielsen --context kind-nielsen-datapulse -n datapulse port-forward --address 127.0.0.1 svc/frontend 13000:3000
kubectl --kubeconfig .local/kubeconfig.nielsen --context kind-nielsen-datapulse -n datapulse port-forward --address 127.0.0.1 svc/grafana 13001:3000
```

Open:

```text
http://127.0.0.1:13000
http://127.0.0.1:13001
```

Run verification:

```sh
python3 scripts/verify_kubernetes.py
```

For controlled failure checks:

```sh
python3 scripts/verify_kubernetes.py --inject-failures
```

Stop the local cluster container without deleting its data:

```sh
python3 scripts/local_kubernetes.py stop
```

Start it again:

```sh
python3 scripts/local_kubernetes.py start
python3 scripts/local_kubernetes.py status
```

The wrapper deliberately has no delete command. Deleting the kind cluster destroys
local persistent data.

## Run Tests

Backend checks from `apps/backend`:

```sh
uv sync --frozen
uv run ruff check src ../../tests/unit/backend ../../tests/integration/backend
uv run ruff format --check src ../../tests/unit/backend ../../tests/integration/backend
uv run mypy src
uv run pytest
```

Frontend checks from `apps/frontend`:

```sh
npm ci
npm run lint
npm run typecheck
npm test
npm run format:check
npm run build
```

Browser integration tests require Playwright Chromium:

```sh
cd apps/frontend
npm exec playwright install chromium
npm run test:e2e
```

Some PostgreSQL integration tests require a disposable test database whose name
starts with `datapulse_test_` and `DATAPULSE_ALLOW_TEST_RESET=1`. Do not point
those tests at retained local, shared, or production data.

## Stop Local Services Safely

Stop the Compose stack while keeping persisted data:

```sh
python3 scripts/local_stack.py down
```

Stop frontend/backend source processes with `Ctrl+C`.

Stop Kubernetes port-forwards with `Ctrl+C`, then stop the dedicated kind node:

```sh
python3 scripts/local_kubernetes.py stop
```

Do not delete `.local/compose.env`, `.local/kubernetes-secrets.json`, Docker
volumes, or the kind cluster unless you intentionally want to reset local state.

## Common Issues

| Symptom                                 | Check                                                                                                                                                                             |
| --------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend shows API unavailable          | Confirm `NEXT_PUBLIC_API_BASE_URL` points to `http://127.0.0.1:18000` for Compose or `http://127.0.0.1:8000` for source backend. Restart `npm run dev` after changing it. |
| CORS error in browser                   | Make sure the backend allows the exact frontend origin. `localhost` and `127.0.0.1` are different origins.                                                                    |
| Compose API is unhealthy                | Run `python3 scripts/local_stack.py status` and check PostgreSQL, Redpanda, MinIO, bootstrap, API, and consumer health.                                                         |
| Consumer health is 503                  | Allow startup time, then check Redpanda health and consumer logs. A stopped or unassigned consumer reports unavailable instead of pretending lag is zero.                         |
| Docker build is slow                    | The first build compiles the pinned MinIO source image and can take several minutes.                                                                                              |
| Kubernetes create refuses to run        | The wrapper protects local machine capacity. Stop unrelated local clusters only with explicit owner approval.                                                                     |
| Reliability evaluation has no incidents | Generate and verify data first; healthy results do not create failure incidents. Some scenarios require specific failed or incomplete snapshots.                                  |

## Important Safety Notes

- This project uses synthetic data only.
- Local credentials are generated under ignored `.local/` files.
- Do not publish `docker compose config` output because it can include resolved
  secrets.
- Migrations do not run automatically for source-mode databases.
- Reliability and investigation commands are trusted local operator commands and
  refuse production mode where implemented.
- Root cause analysis ranks hypotheses from evidence; it does not prove causation.
- Remediation execution and recovery verification are deferred features.
