# FinOps And Reporting

Reporting is read-only and runs inside the backend modular monolith. It builds
structured report documents from existing telemetry, incident, investigation,
remediation and FinOps cost snapshots.

Run the local synthetic demo:

```bash
uv run python -m datapulse.reporting_demo
uv run python -m datapulse.reporting_demo --format markdown
```

The demo does not call AWS. Cost data is simulated and the generated cost report
marks it as `source: simulation`, `actual_bill: false`, and explicitly states that
the estimate is not an actual AWS bill.

Supported report types:

- pipeline health
- data freshness
- data quality
- incident timelines
- root cause
- remediation
- recovery verification
- cost optimisation

Reports can be exported as JSON or Markdown. Missing evidence is reported as
unknown or partial rather than treated as healthy.
