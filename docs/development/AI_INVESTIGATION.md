# Evidence-based incident investigation

The DataOps Orchestrator is an in-process capability of the existing backend. Its
pipeline, Kafka, ETL and Kubernetes capabilities use controlled application tools;
there are no separately deployed agents, agent SDK or new runtime dependency.
MCP is not needed for these internal calls. The scope and security contract are in
[AI investigation feature](../../specs/features/009-ai-investigation.md).

## Run locally

Upgrade through the existing privileged bootstrap/migration procedure to revision
0008 (current head; investigation storage was introduced in 0007) and run the updated backend release. Runtime credentials receive
SELECT/INSERT/UPDATE on `investigations`; a database trigger permits only the first
running-to-final transition and blocks finalized history updates/deletion/truncation.
No retained application database is automatically migrated by tests.

From `apps/backend`, with the existing runtime database configuration:

```sh
.venv/bin/python -m datapulse.reliability_cli list --status open
printf '%s' 'Why did this ETL job fail, and is Kafka lag elevated?' | .venv/bin/python -m datapulse.investigation_cli ask YOUR_INCIDENT_UUID
.venv/bin/python -m datapulse.investigation_cli show YOUR_INVESTIGATION_UUID
.venv/bin/python -m datapulse.investigation_cli list --incident-id YOUR_INCIDENT_UUID
```

`ask` also accepts `--question`. It accepts 1–1000 characters. Standard input avoids
putting the question in the command arguments. Raw question text is used locally
for supported-domain selection and is not persisted or sent to the model; history
retains its digest and canonical intent. Do not put credentials in questions.
This is bounded incident investigation, not general unrestricted chat.

Default mode is **offline**: deterministic findings, citations and conditional
hypotheses work without an API key. Exit 0 means an investigation report was saved,
including a partial report. A dependency/configuration failure that prevents a
report exits nonzero with a redacted message. Production mode refuses these local
commands until the identity/security phase is implemented. No HTTP mutation route
or incident-resolution bypass is introduced.

Reports retain the original incident condition as historical evidence, plus current
requested observations. Freshness/coverage gaps and unavailable tools produce
explicit limitations. Facts are generated from typed measurements; hypotheses are
unverified and root cause remains `undetermined`. Investigations do not close,
acknowledge or remediate incidents. A confirmed ETL error code explains an observed
failure mechanism, not why upstream data disappeared.

## Optional model assistance

The OpenAI Responses adapter is disabled by default. To enable it, configure
`DATAPULSE_OPENAI_API_KEY` externally and set `DATAPULSE_INVESTIGATION` JSON with:

- `provider: "openai"` and `live_enabled: true`.
- `model`: your explicitly selected model supporting function calling and structured
  outputs; the project does not silently select one.
- `input_usd_per_million` and `output_usd_per_million`: reviewed prices for that model.
- `max_cost_usd`: an explicit per-investigation ceiling (default 0.02, maximum 1).

No live call or provider cost was incurred during this phase. API tests use simulated
responses. Review [provider pricing](https://openai.com/api/pricing/) and
[data controls](https://developers.openai.com/api/docs/guides/your-data) for your
account before opting in. `store:false` disables application response storage; it
is not a claim of zero retention under every provider/account policy.

The model can request four fixed functions with empty arguments and prioritize
existing finding IDs or eligible hypothesis codes. It cannot supply factual prose,
metrics, URLs, shell commands, namespaces or job IDs. Invalid output, refusals and
timeouts produce a partial deterministic fallback. Each round is a stateless
request carrying the updated sanitized evidence; no raw model reasoning is stored.

Default bounds: 3 model rounds, 8 tool calls, 30-second cooperative deadline,
8-second provider timeout, 1024 output tokens per request and 24576 input bytes.
These are configurable within limits through the same JSON setting. Requests use a
conservative input-token reservation based on UTF-8 bytes plus framing overhead and
operator-supplied prices. This is a guard, not a billing guarantee if prices are
incorrect. Failed responses can have unknown usage: `usage_complete:false` marks
that known token counters are incomplete, rather than asserting zero cost.
Network retries, redirects and ambient proxies are disabled. External call timeouts
are bounded; the orchestrator checks elapsed time between calls and does not claim
preemptive cancellation of arbitrary code.

## Optional Kubernetes evidence

Disabled by default. When unavailable, the report says so. Enable
`kubernetes_enabled:true` only for a backend process running inside the intended
local cluster with the narrowly scoped `investigation-reader` service account.
The opt-in [RBAC manifest](../../infrastructure/kubernetes/investigation-reader.yaml)
is not applied by normal deployment stages. It grants only get/list on pods in
namespace `datapulse`; it grants no Secrets, logs, exec, mutation or cluster-wide
permissions. A same-backend diagnostic pod can explicitly mount that service
account token and CA at Kubernetes' standard service-account path. No new business
service is needed or automatically deployed.

The adapter makes one fixed verified-TLS GET to the namespace pod list, caps response
size/count, rejects incomplete pagination and discards pod specs, messages,
annotations and arbitrary names before the model/history boundary. It returns only
known workload labels, observed readiness/restart counts and allowlisted reasons.
Absent workloads are not proof of healthy desired state; this reader does not query
Deployment desired replicas or establish causation. Token/CA paths and API host are
fixed by code, not supplied by a model. Do not give the existing API pod a broader
service account merely to enable this optional diagnostic read.

## History and limits

Each run stores configuration, prompt/redaction versions, evidence digests and
observation/collection times, findings/citations, tool trace, provider usage and
limitations. Start/finalization audit records commit atomically with the run change.
Final reports are immutable. A crash can leave a visible `running` attempt; inspect
it and start a new run with a new UUID. Automatic replay/recovery of interrupted
model calls and retention automation are deferred. List queries return at most 50
newest runs; `show` retrieves a selected full report.

There is no hosted authentication, incident UI, free-form log retrieval, autonomous
remediation, root-cause proof, multi-pipeline catalogue or performance SLA in this
phase. The [verification report](../testing/AI_INVESTIGATION.md) distinguishes real
PostgreSQL execution from simulated infrastructure/provider responses.

The root cause analysis feature adds an explicit deterministic `analyze` command with a separate temporal
analysis field. Existing `ask` behavior remains unchanged. See the
[root cause and impact guide](ROOT_CAUSE_ANALYSIS.md).
