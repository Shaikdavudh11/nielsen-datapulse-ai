# Bounded evidence-based investigation

The AI investigation feature implements FR-09 and the local investigation subset of FR-15, retaining
FR-13's verification gate and SEC-07/08/09. One backend release owns all orchestration,
logical investigation capabilities, tools and history. No business microservices.

## Delivery order and boundaries

1. Typed evidence, structured results and deterministic DataOps orchestrator with
   pipeline, Kafka, ETL and Kubernetes capabilities; unit/security tests.
2. Controlled application read interfaces, optional provider/Kubernetes adapters,
   validated configuration, adapter tests and least-privilege reader configuration.
3. Investigation persistence, atomic audit, trusted local CLI and PostgreSQL tests.
4. Synthetic incident question demonstration, operator documentation and local commits.

Investigation may call incidents, telemetry and audit only through public interfaces.
Composition wires adapters; modules never import another module's persistence.
No database transaction is held during external calls. Existing deterministic rules
remain authoritative. No incident transition, remediation, shell, SQL, arbitrary
URL/path, raw log search or unrestricted infrastructure tool is exposed to a model.

## Operator contract

A trusted local operator invokes a backend CLI with an incident UUID and a question.
The question is bounded to 1000 characters and used locally to select a controlled
focus (pipeline/Kafka/ETL/Kubernetes); the incident's domain is always included.
Raw question text is not retained or sent to a provider. Store only its SHA-256 and
a canonical intent label. This prevents copying pasted credentials into history or
prompts and deliberately limits this phase to incident investigation questions.
No unauthenticated HTTP mutation route or hosted identity stub is introduced.

The report contains investigation/incident IDs, canonical question intent, state,
provider mode, prompt/redaction versions, immutable evidence manifest with collection
and observation timestamps/digests, deterministic findings with exact citations,
optional prioritized finding IDs, bounded unverified hypotheses and explicit gaps.
Root cause remains undetermined unless a later causal verification capability proves
it. An observed ETL failure code is a finding, not proof of an upstream root cause.

## Evidence and tools

Four allowlisted tools have empty argument schemas. The composition root binds them
to the selected incident/group/job and fixed local datapulse namespace. Neither the
question nor provider can select a different incident, namespace, target or endpoint.

- Pipeline: the incident's latest saved rule evaluation plus fresh telemetry quality,
  freshness, throughput and manifest completeness observations.
- Kafka: consumer heartbeat/assignment state and committed-offset lag from telemetry;
  stale/missing observations are unavailable rather than zero/healthy.
- ETL: the bound job's controlled state, attempts and allowlisted failure codes, with
  timestamps. No arbitrary job lookup, object path or raw exception content.
- Kubernetes: optional fixed-namespace pod-status reader, exposing only aggregates
  for known application workload labels, readiness/restarts and allowlisted reasons.
  It cannot fetch logs, Secrets, exec, mutate workloads or list other namespaces.

Evidence snapshots are typed and bounded. Arbitrary labels, messages, annotations,
raw payloads, question text and credentials are omitted before persistence/provider
submission. Historical findings are labelled historical; unavailable/stale evidence
is visible. Kubernetes unavailable/disabled does not imply a healthy cluster.

MCP is deferred: these are typed in-process application functions, with no external
MCP integration requiring a protocol boundary. Adding a tool server here would add
operation and trust surface without a useful integration. A future MCP adapter must
use exactly the same tool scopes, validation, budgets and evidence rules.

## Model use and safety

Default mode is deterministic/offline and fully usable without a key. Provider
selection is optional; an OpenAI Responses adapter may be configured explicitly,
with model ID, secret key, reviewed per-token prices and per-investigation spending
ceiling. No model is silently selected and no live paid call occurs during development.
The core uses a provider-neutral protocol. A fake provider is labelled as a test.

The model may request one of the four application tools or return structured IDs
that prioritize already-generated findings and select allowlisted hypotheses.
It cannot author factual prose, numbers, timestamps, infrastructure state or root
causes. The server checks every selected ID and hypothesis prerequisite against
collected evidence and renders factual text itself. Citing a real evidence ID does
not make arbitrary model prose trustworthy, so such prose is rejected entirely.

Bound input/output sizes, model rounds, tool calls and wall-clock time; enforce
adapter timeouts and a conservative configured-price token estimate before each
network request. Record safe usage/failure codes, never provider response bodies
or credentials. Timeouts, malformed/refused output, unknown tools, invalid arguments,
forged citations and budget exhaustion yield a partial deterministic report.
External I/O has per-call bounds; deadlines are checked between calls, not claimed
as preemptive cancellation of arbitrary Python code. No automatic provider retries.

Provider requests use the fixed HTTPS Responses endpoint, TLS, no redirects or
ambient proxy credentials, `store:false`, and strict function/output schemas. Treat
provider output as untrusted even with schema enforcement. Live use requires an
operator's explicit opt-in and review of provider/account data handling and pricing.

## Persistence and acceptance

Migration 0007 introduces investigation runs only when this feature needs them.
Start and final report/history transitions include atomic audit. Finalized reports
are immutable; unknown/crashed running attempts cannot be silently rerun under the
same UUID. A new attempt gets a new UUID. Read/list queries are bounded. Pending
runs after interruption remain visible; automatic lease recovery is deferred.

Tests cover all four capability routes, scoped tool calling, evidence citations and
freshness, raw-text/credential omission, prompt-injection attempts, fabricated metrics
and citations, unsupported tools/arguments, provider failure/refusal/timeout and
budgets, Kubernetes projection/RBAC, migration round-trip, audit rollback and durable
history. Acceptance: a question about a simulated persisted incident produces a
structured report with real stored evidence, controlled tool trace and no invented
root cause. Tests distinguish simulated adapter/provider behavior from live calls.

Official protocol references consulted for implementation:
[OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling),
[structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs),
[Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Core checkpoint: typed evidence/results, all four logical capability routes,
server-rendered facts, hypothesis prerequisites and bounded provider-neutral tool
orchestration are implemented. Eleven focused unit/security tests, Ruff and strict
mypy passed. Adapter/persistence verification follows; no live model call was made.

Adapter checkpoint: controlled incident/telemetry reads, optional fixed-endpoint
OpenAI Responses and namespace-scoped Kubernetes adapters, plus opt-in reader RBAC
are implemented. All 193 backend tests passed against disposable PostgreSQL;
Ruff and strict mypy passed. Network responses were simulated for adapter tests;
no model or Kubernetes API request was made. Reports mark usage incomplete when a
provider fails, rather than claiming an unknown failed call cost zero tokens.

Persistence checkpoint: migration 0007, immutable finalized investigations, atomic
start/finish audit and the ask/show/list CLI are implemented. All 202 backend tests
passed with real disposable PostgreSQL, including migration round-trips, actual
incident questions, evidence citations, stale data, audit rollback and history
protection. Unknown pipeline measurements are explicit report limitations. The
[operator guide](../../docs/development/AI_INVESTIGATION.md) documents local use.

Final acceptance: 206 backend tests passed with no skips, including the actual
incident/question/collection/history workflow with simulated OpenAI transport and
Kubernetes observations. The provider requested the fixed Kubernetes function and
selected only existing facts. The report cited ETL incomplete-input history, lag
1500 and simulated pod readiness/restarts; it preserved unknown root cause and
evidence gaps. Concurrent finalization committed one report and one final audit.
Ruff/format, strict mypy, module boundaries and migration metadata/round-trip passed.
See the [verification report](../../docs/testing/AI_INVESTIGATION.md).
