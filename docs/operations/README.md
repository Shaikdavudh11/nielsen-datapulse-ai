# Operations Documentation

## Monitoring

Use `/health/live`, `/health/ready`, `/health/database`, Prometheus metrics,
Grafana dashboards and Loki logs for local monitoring. See
`docs/development/OBSERVABILITY.md`.

## Incident Investigation

Run reliability evaluation, list open incidents, then investigate using bounded
evidence tools. See `docs/development/DATA_RELIABILITY.md` and
`docs/development/AI_INVESTIGATION.md`.

## Root Cause Analysis

Use `datapulse.root_cause_demo` or stored investigation workflows to produce
ranked hypotheses and downstream impact reports. See
`docs/development/ROOT_CAUSE_ANALYSIS.md`.

## Remediation And Recovery

Use action policies, separate approval, execution history and independent
recovery checks. API success alone is not recovery. See
`docs/development/SAFE_REMEDIATION.md`.

## Backup, Disaster Recovery And Troubleshooting

Backup and recovery procedures are in `docs/development/BACKUP_RECOVERY.md`.
Local stack troubleshooting is in `docs/development/LOCAL_SETUP_RUN.md`.
Security residual risks are in `docs/operations/SECURITY_ASSESSMENT.md`.

Hosted disaster recovery remains a release gate until live restore drills are
performed in an approved environment.
