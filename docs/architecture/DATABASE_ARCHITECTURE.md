# Database Architecture

PostgreSQL is the primary durable store. The backend uses SQLAlchemy repositories
and Alembic migrations under `apps/backend/alembic/versions`.

Implemented migration sequence:

- `0001_baseline.py`: baseline application schema.
- `0002_audit.py`: append-only audit.
- `0003_streaming.py`: streaming receipts.
- `0004_processing.py`: processing jobs and dataset history.
- `0005_delivery_evidence.py`: delivery/evidence storage.
- `0006_incidents.py`: incident state and events.
- `0007_investigations.py`: investigation reports.
- `0008_dependency_graphs.py`: versioned dependency graphs.
- `0009_remediation_actions.py`: remediation actions and events.

Runtime database principles:

- app credentials are least privilege
- owner/bootstrap credentials are separate
- migrations run through Alembic
- audit writes are part of domain transactions
- modules do not write directly into another module's tables
- restore events invalidate prior remediation approvals before dispatch resumes
