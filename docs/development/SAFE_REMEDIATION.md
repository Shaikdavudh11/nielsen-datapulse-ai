# Safe Remediation

Safe remediation is implemented as a backend module in the modular monolith. It
records proposals, policy snapshots, approvals, execution attempts, recovery checks
and audit events in the primary PostgreSQL database.

Run the synthetic demo without touching infrastructure:

```bash
uv run python -m datapulse.remediation_demo
```

The demo prints two scenarios:

- a verified restart recovery where every required health check is healthy
- an unsuccessful recovery where the provider response is OK but lag/freshness or
  downstream health still fails

Disruptive actions require a separate human approver before execution. The
requester cannot approve or execute their own disruptive action. Recovery is only
successful when pipeline health, consumer lag, data freshness, processing success,
data completeness and downstream service health are all healthy.
