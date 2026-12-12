# FinOps And Reporting Verification

Verification coverage:

- pipeline health, freshness and quality report generation
- JSON and Markdown export
- simulated cost report disclosure
- rejection of simulated cost data marked as an actual bill
- idle resource, storage growth, expensive workload and unexpected consumption findings
- aggregate utilisation guidance when no FinOps threshold is crossed

Focused checks:

```bash
uv run pytest ../../tests/unit/backend/test_reporting.py
uv run python -m datapulse.reporting_demo
```

No real AWS billing call is made. Simulated estimates are deliberately labelled as
planning estimates and must not be presented as actual AWS bills.
