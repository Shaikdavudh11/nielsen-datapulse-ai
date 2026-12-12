# Development roadmap

Status: dependency-ordered planning baseline. The product and architecture baseline creates documentation only.
No application, workflow, infrastructure configuration, dependency installation,
or deployment is authorised merely by appearing in this roadmap.

Progress after the application foundation: P1 specifications are committed. The Next.js/FastAPI
application foundation, live health integration, dependency lockfiles, and local
tests are implemented under the [application foundation feature](features/003-application-foundation.md).
This completes only that specified subset of P2. PostgreSQL, SQLAlchemy/Alembic,
Compose, and CI remained unimplemented at that point. The database and domain foundation adds PostgreSQL,
SQLAlchemy/Alembic, audit persistence, and module boundary checks under
[database and domain foundation feature](features/004-database-domain-foundation.md). Compose and CI still
remain; the whole P2 exit gate is not yet satisfied.

The synthetic streaming infrastructure explicitly advances Kafka/MinIO infrastructure from P8 and
adds Compose from P2. These do not imply completion of intervening identity,
incident, AI or remediation features. See
[synthetic streaming infrastructure feature](features/005-synthetic-data-infrastructure.md).

The ETL processing feature implements the bounded synthetic ETL subset of P4: deterministic
transformation/enrichment, exact completeness, durable jobs/history and dataset
publication under the [ETL processing feature](features/006-etl-processing.md). Identity/catalog,
continuous scheduling and general quality/observability features remain deferred.

The Kubernetes observability feature implements the local observability subset of P5 and Kubernetes exercise
from P9: staged deployments, bounded metrics/logs, Grafana dashboards and synthetic
failure/recovery checks. See the [Kubernetes observability feature](features/007-kubernetes-observability.md).
This does not complete incident management, hosted security, AWS or production SLOs.

The data reliability feature adds deterministic telemetry rules and the detection/correlation subset
of incident management under the [data reliability feature](features/008-data-reliability.md).
Eight configurable detections, durable evidence, atomic audit and a local operator
CLI are implemented. Identity, incident UI, full lifecycle/verification, impact
analysis, continuous scheduling and AI remain deferred.

The AI investigation feature implements the bounded local investigation subset of P6 under
[AI investigation feature](features/009-ai-investigation.md): four controlled evidence capabilities,
deterministic findings, optional model tool selection, history and atomic audit.
Live provider configuration is opt-in; hosted identity, UI, general free-form tool
use, confirmed root causes and remediation remain gated.

The root cause and downstream impact feature implements versioned synthetic dependency graphs, temporal correlation,
ranked evidence-based hypotheses and downstream impact under
[root cause and downstream impact feature](features/010-root-cause-impact.md). Local `analyze` reports reuse the
investigation store; optional read-only monitoring/Kubernetes adapters remain
opt-in. Confirmed causation, hosted identity, general pipeline registration,
remediation and recovery verification remain outside this implementation.

## Delivery rules

Use [AGENTS.md](../AGENTS.md) and the
[architecture decision register](architecture/SYSTEM_ARCHITECTURE.md) for every
feature. Write its specification, API/event contracts, data changes, dependencies,
security cases, and acceptance tests before implementation. Implement and verify
one independently reviewable feature at a time, then make a Conventional Commit.
Keep commits local unless the user explicitly asks to push that work.

Current repository licensing remains pending; do not add a license without owner
approval. This roadmap does not supersede the prohibition on premature phases.

## Dependency graph

```mermaid
flowchart LR
    P0[P0 Foundation] --> P1[P1 Specifications]
    P1 --> P2[P2 Application skeleton]
    P2 --> P3[P3 Identity, audit, registry]
    P3 --> P4[P4 Synthetic runs and telemetry]
    P4 --> P5[P5 Incidents, impact, observability]
    P5 --> P6[P6 Evidence-based investigation]
    P6 --> P7[P7 Approval, execution, recovery]
    P7 --> P8[P8 Streaming and infrastructure adapters]
    P8 --> P9[P9 Deployment and operational validation]
```

Order provides a working deterministic path before AI and execution. It does not
require building every item in a phase in one commit. In each phase, deliver the
listed sequence as separate specified features where independently reviewable.

## Phases and exit criteria

| Phase | Scope and implementation order | Dependencies / decisions first | Exit evidence |
| --- | --- | --- | --- |
| P0 — repository foundation | Public repository, local connection, initial structure, instructions and ignore rules. Completed in prior work. | None. | Existing `b26647d` foundation commit and preserved master-instructions history. Prior push is historical; future pushes require explicit instruction. |
| P1 — product and architecture | Requirements -> module/data/security architecture -> stack gates -> roadmap/ADR -> documentation validation. Completed in the specification baseline. | Supplied master brief and public evidence register; reconcile any additional project-knowledge brief if supplied. | Ten requested documents, valid internal references, requirements/phase traceability, explicit assumptions/decision register, local documentation commit. No runtime capability claimed by the specification baseline. |
| P2 — application foundation | Specify package layout -> central configuration/dependency lockfiles -> FastAPI and Next.js shells -> PostgreSQL/SQLAlchemy/Alembic -> health endpoints -> Compose -> basic CI/test tooling and boundary checks. | Runtime/package-manager versions, SQLAlchemy execution model, configuration schema, migration conventions, test tools. | Clean local startup, config failures, database connectivity, migration round-trip where safe, liveness/readiness, contract and boundary checks. FR-18 begins; NFR-01/NFR-14/NFR-15. |
| P3 — access and registry | Identity/session/RBAC -> atomic audit -> pipeline/stage/dataset catalogue -> dependency graph/policy versions -> matching UI. | Identity provider/session library, resource scopes and grant model; no hosted auth stub. | FR-01–FR-03/FR-14 and relevant FR-15 screens; auth negatives, audit rollback, optimistic conflicts, graph cycles; SEC-01–SEC-04. |
| P4 — deterministic pipeline and telemetry | Define fixtures/events -> synthetic stage runner -> ingestion/deduplication -> durable jobs -> health/freshness/quality rules -> instrumentation. | Event schemas, schedules, state transitions, job lease/retry rules, bounded fixture storage. | FR-04–FR-06; FS-02–FS-05; concurrent/reordered ingestion and crash recovery tested. Lag-specific rules remain deferred to P8. |
| P5 — incidents and operator visibility | Correlation/severity -> timeline -> saved graph impact -> incident views -> Prometheus/Grafana and scoped log collection as needed. | Incident fingerprints, debounce policy, evidence availability, metric labels/retention. | FR-07/FR-08 and incident parts of FR-15; FS-01/FS-12; NFR-02/NFR-03 experiments with reported results and limitations. |
| P6 — investigation | Evidence manifest/query interfaces -> deterministic report -> model adapter/output validator -> bounded tool workflow -> evaluations and UI. | Provider/model, data handling, token/money budgets, prompt/output schema and tool allowlist. | FR-09; FS-07/FS-08 using unavailable-evidence fixtures even before object storage; evidence citations, injection resistance, abstention, outage fallback. |
| P7 — controlled remediation and recovery | Typed action catalogue/proposal -> separate approval -> atomic dispatch and attempt ledger -> synthetic retry executor -> reconciliation -> independent verification -> UI. | Target/idempotency contract, approval lifetime, scoped principals, versioned preconditions and recovery policy, kill switch. | FR-10–FR-13 and remaining FR-15; FS-09–FS-11; no self-approval, stale approval, duplicate dispatch, or false recovery. Full local demonstrator journey works. |
| P8 — streaming and infrastructure evidence | Select broker -> streaming adapter/checkpoints/quarantine -> lag rules -> object evidence storage -> scoped read-only infrastructure adapter -> expanded failure exercises. | Broker/distribution/versions/license, topic contracts, object lifecycle, exact target environment and read permissions. | FR-16/FR-17 and lag portion of FR-06; FS-03/FS-06/FS-07/FS-13; adapter outages and backlog/replay observable without new business services. |
| P9 — deployment and operational validation | Reproducible images -> Kubernetes exercise -> reviewed AWS/Terraform design and cost plan -> approval-gated deployment -> backup/restore -> load and reliability experiments -> runbooks. | Region/compute/database choices, domain/TLS, identity, network, secrets, cost ceiling, operational ownership and explicit infrastructure permission. | FR-18 complete; FS-14; measured NFRs, tested restore/rollback, security review, deployment/version manifest and documented residual risks. |

## Feature dependency rules

- Audit and identity precede privileged registry changes and any hosted exposure.
- A catalogue and graph precede observations and downstream impact.
- Durable telemetry and deterministic rules precede incident and AI conclusions.
- Evidence contracts and validation precede live model/tool calls.
- Proposals, scoped approvals, atomic claims, and executor idempotency precede any
  enabled mutation. Recovery checks must exist before the executor is released.
- Optional infrastructure follows the scenario that needs it, not stack popularity.
- Backups, restore invalidation, secrets, network limits, and cost review precede
  any hosted demonstration that claims durable/reliable operation.

## Open choices and blocking conditions

| Item | Current position | Must resolve before |
| --- | --- | --- |
| Additional project-knowledge brief | No separate attachment was accessible. Current sources are fully identified in the PRD. | Implementing any feature that a later brief changes; reconcile requirements instead of assuming hidden details. |
| Runtime/tool versions | Not installed or pinned in the specification baseline. | P2 dependency changes, with supported-version and compatibility checks. |
| SQLAlchemy/session model and detailed schema | Transaction/ownership invariants are fixed; concrete implementation follows a feature spec. | P2 persistence implementation. |
| Identity provider/session package | OIDC plus backend sessions selected; provider/vendor undecided. | P3 authentication implementation and any hosted exposure. |
| Numerical targets and resource fit | A-04 proposed profile, not an achieved SLA. | Benchmark publication or scope/target changes; record actual hardware and any revised rationale. |
| LLM model/provider/pricing/data handling | Provider-neutral design; deterministic fallback required. | P6 paid/network model integration, with configured budget and redaction checks. |
| Broker and object-store distribution | Kafka-compatible adapter and optional MinIO proposed. | P8 dependency introduction, with license/resource/compatibility review. |
| New remediation actions | Only synthetic retry is in the baseline. | Any new executor; require its own threat cases, approval, idempotency and recovery specification. |
| AWS deployment topology/budget | Private data plane and scoped access required; no account details assumed. | P9 Terraform implementation and approval-gated apply; no implicit spend authorisation. |
| License | Owner approval pending from the repository foundation. | Adding `LICENSE` or declaring a repository license. |

These are recorded phase gates, not untracked architectural decisions. When one is
resolved, update its owning specification/decision before the dependent code.
Record a new ADR for changes to topology, trust boundaries, storage authority,
execution semantics, or major operational tradeoffs.

## Definition of done

Each feature links FR/NFR/SEC/FS IDs to meaningful tests; validates happy paths,
failure paths, authorisation and replay where relevant; passes required checks;
updates documentation/runbooks; and receives a focused local commit. Report exact
commands/outcomes and limitations. No fabricated test passes, uptime, scale,
accuracy, or recovery improvements. Passing mocked tests does not establish live
adapter compatibility or safe infrastructure operation.

For the specification baseline, verify file presence, Markdown links/anchors, requirement references,
phase/decision consistency, diagrams where tooling permits, whitespace, and the
documentation-only diff. Runtime tests are not applicable yet. Do not push the
documentation commit unless the user separately requests it.
