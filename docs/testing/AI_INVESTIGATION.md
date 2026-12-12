# AI Investigation Verification Evidence

Verified locally on 2026-12-13 (Asia/Kolkata), with the existing Python 3.13 environment
and isolated disposable PostgreSQL 17. All incident/input data is synthetic.
No live LLM request, cloud change or Kubernetes deployment is claimed.

## Final verification

The full backend suite passed **206 tests, no skips**, including all prior tests.
Ruff lint/format and strict mypy passed (76 backend source files). Real PostgreSQL checks covered Alembic upgrade/downgrade,
metadata agreement, scoped incident/telemetry reads, ask/show/list, evidence-linked
findings, immutable finalized reports, duplicate run refusal, fixed scope, atomic
audit rollback and visible interrupted runs. Schema head is 0007.

From `apps/backend`, the recorded suite command was:

```sh
DATAPULSE_TEST_DATABASE_URL='postgresql+psycopg://shaik@localhost:55434/datapulse_test_p04?host=/private/tmp/datapulse-p04-pg' DATAPULSE_ALLOW_TEST_RESET=1 .venv/bin/pytest -q --tb=short
```

That URL is a password-free disposable local test database. Use your own explicitly
opted-in `datapulse_test_` database when reproducing; the fixture resets it. Never
point these fixtures at retained application/Kubernetes data.

## Security and adapter coverage

- Four logical investigation capabilities produce deterministic facts with citations.
- Model-selected finding IDs and hypotheses must exist and satisfy evidence prerequisites.
- Unknown tools, cross-scope arguments, fabricated metrics/citations, unsupported factual
  text, malformed output, refusals, provider timeout and budget exhaustion are rejected
  or fall back to partial deterministic reports.
- Raw questions, unknown failure messages, pod annotations/specs, provider errors and
  credential canaries are omitted from persisted/report/provider evidence.
- HTTPS transport rejects redirects and oversized bodies, verifies TLS, closes its
  connection, and uses no ambient proxy or automatic retry.
- Kubernetes projection rejects unexpected namespaces and incomplete pagination;
  opt-in RBAC grants only get/list pods within `datapulse`.
- Model usage is marked incomplete on failures; no zero-cost assertion is made for
  a request whose response is unavailable.

Adapter network responses are simulated in tests. Real PostgreSQL and actual
application domain logic execute; no test result is represented as a successful
live OpenAI or Kubernetes API call. The existing Kubernetes node remains stopped.
The optional reader RBAC has not been applied.

## Operational boundaries

Operator acceptance is through the local CLI, with offline mode as the default.
No frontend changes or unauthenticated API routes were added; browser tests were
not rerun. No live model/model-price selection was made. Live use requires explicit
configuration, a supplied environment key and reviewed pricing/data handling.
MCP remains deferred because the implemented tools are internal application calls.

Final reports retain evidence gaps and root cause `undetermined`. Investigations
never resolve or mutate incident state, execute remediation or grant approval.
See the [operator guide](../development/AI_INVESTIGATION.md) for commands and limits.

## End-to-end demonstration

The dedicated acceptance test executed the real ETL/incident and
investigation persistence logic against PostgreSQL. OpenAI HTTP transport and
Kubernetes pod data were simulated explicitly. It used the actual Responses adapter
serializer/parser, not a replacement orchestrator, and made no network call.

A question about a failed ETL job and elevated Kafka lag produced:

- A historical incident finding and current ETL state `failed`, attempt 1.
- The stored controlled failure code `incomplete_input`.
- Kafka consumer lag 1500, above its configured threshold 1000.
- A provider-requested `kubernetes` tool call with empty arguments.
- A simulated consumer workload with 0/1 pods ready, two container restarts and
  `CrashLoopBackOff` reported by the fixture.
- Citations for every finding; unverified input-arrival/workload hypotheses.
- `mode:model_assisted`, `state:partial`, `root_cause:undetermined`; the original
  incident remained open. Recorded model tokens in this test are simulated usage,
  not real provider billing or a cost/performance measurement.

The two dedicated demonstration/concurrent-finalization tests passed:

```sh
.venv/bin/pytest ../../tests/integration/backend/test_investigation_demo.py -q -s
```

Use the same disposable-database environment from the full-suite command above.
Concurrent finalization produced one persisted result and one final audit event.
The complete 206-test regression suite then passed. No application database was
migrated by these tests; retained environments still require normal bootstrap.

Small implementation issues (formatting and a missing optional reader parameter)
were caught by lint/type checks and corrected before the successful test runs.
No failed test or unexecuted live integration is reported as a success.

After verification, the isolated PostgreSQL test instance was stopped. Kubernetes
and retained application data were left unchanged. No paid model call was made.
