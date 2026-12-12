# Backup And Recovery

Backups and restores are operational procedures, not proof of recovery by
themselves. A restore must be followed by application and data verification.

## Local development

Use local backups before schema experiments or destructive fixture changes:

```bash
pg_dump "$DATABASE_URL" --format=custom --file=datapulse-local.dump
```

Restore into a clean local database first, then run migrations and tests:

```bash
pg_restore --clean --if-exists --dbname="$DATABASE_URL" datapulse-local.dump
```

For object evidence or artifacts, mirror the MinIO bucket to local storage with a
reviewed operator command and keep the backup outside the repository. Do not
commit dumps, object archives, `.env` files or credentials.

## AWS blueprint

The Terraform blueprint enables RDS automated backups and encrypted storage. The
artifact S3 bucket uses encryption, public-access blocks, versioning and
noncurrent-version expiration. Real restore drills require explicit AWS approval
and an isolated restore target.

Before hosted promotion:

- take a database snapshot before high-risk migrations
- restore snapshots into an isolated environment first
- keep Terraform state, plans and real variables outside Git
- invalidate prior remediation approvals after database restore
- keep dispatch disabled until reconciliation is complete

## Recovery verification

After any restore or remediation, verify more than the API response:

- pipeline health is healthy
- consumer lag is within policy
- data freshness is within policy
- processing succeeds for the affected workload
- completeness checks pass
- downstream service health is healthy
- audit and incident timelines record the action and verification result

If any check fails, mark the recovery unsuccessful and keep the incident open.
