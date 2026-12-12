# Failure Testing Verification

Verification coverage:

- all fifteen required failure and recovery scenarios are present
- every scenario reports detection and investigation timings
- diagnosis and downstream impact accuracy are compared to expected labels
- false positives are counted from unexpected breached reliability rules
- remediation failure and successful recovery are explicitly represented
- JSON and Markdown exports disclose that results are simulated

Focused checks:

```bash
cd apps/backend
uv run pytest ../../tests/unit/backend/test_failure_evaluation.py
uv run python -m datapulse.failure_evaluation_demo --format markdown
```

Passing these tests does not prove live Kafka, Kubernetes, database, storage or
downstream-service resilience. Live chaos testing would require a separately
approved environment, blast-radius limits and operator authorization.
