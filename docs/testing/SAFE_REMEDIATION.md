# Safe Remediation Verification

Verification coverage:

- policy rejects unapproved targets and excessive scale requests
- disruptive actions cannot execute before approval
- requesters cannot execute their own disruptive actions
- recovery verification requires all six health dimensions
- PostgreSQL history records proposal, approval, execution and verification events
- audit records are written for proposal, approval and final outcome
- append-only remediation events reject direct mutation

The synthetic demo command demonstrates both acceptance scenarios without mutating
infrastructure:

```bash
uv run python -m datapulse.remediation_demo
```

Successful recovery is represented by all required checks healthy. Unsuccessful
recovery is represented by an accepted provider/API response with unhealthy or
unknown post-action health evidence.
