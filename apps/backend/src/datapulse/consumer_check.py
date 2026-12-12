"""Container health command, using the same backend configuration and modules."""

from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.modules.telemetry.repository import TelemetryRepository


def main() -> int:
    database = None
    try:
        settings = Settings()
        database = Database(settings)
        return int(TelemetryRepository(database).health(settings.kafka_group).status != "ok")
    except Exception:
        return 1
    finally:
        if database:
            database.close()


if __name__ == "__main__":
    raise SystemExit(main())
