from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version

from datapulse.core.config import Settings
from datapulse.core.errors import ApplicationError
from datapulse.modules.health.contracts import HealthCheck, HealthResponse


@dataclass
class ApplicationState:
    ready: bool = False


class HealthService:
    def __init__(self, settings: Settings, state: ApplicationState) -> None:
        self.settings = settings
        self.state = state

    def assert_ready(self) -> None:
        if not self.state.ready:
            raise ApplicationError("not_ready", "The application is not ready.")

    def snapshot(self) -> HealthResponse:
        self.assert_ready()
        return HealthResponse(
            service="Nielsen DataPulse API",
            version=version("nielsen-datapulse-backend"),
            environment=self.settings.environment,
            checked_at=datetime.now(UTC),
            checks=[HealthCheck()],
        )
