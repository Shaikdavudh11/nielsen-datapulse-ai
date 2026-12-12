from alembic import context
from datapulse.core.config import Settings
from datapulse.core.database import Base, Database
from datapulse.modules.audit import models  # noqa: F401
from datapulse.modules.catalog import models as catalog_models  # noqa: F401
from datapulse.modules.incidents import models as incident_models  # noqa: F401
from datapulse.modules.investigation import models as investigation_models  # noqa: F401
from datapulse.modules.remediation import models as remediation_models  # noqa: F401
from datapulse.modules.telemetry import (
    evidence_models,  # noqa: F401
    job_models,  # noqa: F401
)
from datapulse.modules.telemetry import models as telemetry_models  # noqa: F401

settings = Settings()
if settings.database_url is None:
    raise RuntimeError("DATAPULSE_DATABASE_URL is required for migrations")
if context.is_offline_mode():
    context.configure(
        url=settings.database_url.get_secret_value(),
        target_metadata=Base.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    database = Database(settings)
    try:
        with database.engine.connect() as connection:
            context.configure(
                connection=connection, target_metadata=Base.metadata, compare_type=True
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        database.close()
