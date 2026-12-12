from typing import Annotated, cast

from fastapi import Depends, Request

from datapulse.core.config import Settings
from datapulse.modules.health.service import ApplicationState, HealthService


def get_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def get_application_state(request: Request) -> ApplicationState:
    return cast(ApplicationState, request.app.state.lifecycle)


def get_health_service(
    settings: Annotated[Settings, Depends(get_settings)],
    state: Annotated[ApplicationState, Depends(get_application_state)],
) -> HealthService:
    return HealthService(settings, state)


HealthDependency = Annotated[HealthService, Depends(get_health_service)]
