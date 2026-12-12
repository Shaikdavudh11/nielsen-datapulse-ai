# Failure Testing And Engineering Evaluation

Failure testing is implemented as a deterministic simulation harness in the
backend modular monolith. It reuses existing reliability, root-cause and impact
modules instead of creating a separate service.

Run the JSON report:

```bash
cd apps/backend
uv run python -m datapulse.failure_evaluation_demo
```

Run the Markdown report:

```bash
cd apps/backend
uv run python -m datapulse.failure_evaluation_demo --format markdown
```

The report covers all required failure scenarios and records detection time,
investigation time, diagnosis accuracy, downstream impact accuracy, remediation
success, recovery verification and false positives.

## Important limitation

The command does not stop Kafka consumers, crash pods, exhaust real CPU or memory,
disconnect storage, break the database, call AWS or execute remediation. Timings
are deterministic synthetic scenario timings. They are useful for regression
testing engineering logic, not for claiming production SLOs.
