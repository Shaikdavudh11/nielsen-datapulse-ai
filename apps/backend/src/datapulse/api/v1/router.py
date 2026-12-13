from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response
from pydantic import BaseModel, ConfigDict

from datapulse.api.dependencies import HealthDependency
from datapulse.api.v1.platform import router as platform_router
from datapulse.api.v1.platform_investigations import router as platform_investigations_router
from datapulse.api.v1.platform_pipelines import router as platform_pipelines_router
from datapulse.api.v1.platform_remediation import router as platform_remediation_router
from datapulse.api.v1.platform_telemetry import router as platform_telemetry_router
from datapulse.api.v1.platform_workbench import router as platform_workbench_router
from datapulse.core.errors import ERROR_RESPONSES
from datapulse.modules.health.contracts import HealthResponse

router = APIRouter(prefix="/api/v1", responses=ERROR_RESPONSES)
router.include_router(platform_router)
router.include_router(platform_pipelines_router)
router.include_router(platform_investigations_router)
router.include_router(platform_remediation_router)
router.include_router(platform_telemetry_router)
router.include_router(platform_workbench_router)


class HealthQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")


@router.get("/health", tags=["health"], response_model=HealthResponse, operation_id="get_health")
async def get_health(
    response: Response,
    health: HealthDependency,
    query: Annotated[HealthQuery, Query()],
    request_id: Annotated[UUID | None, Header(alias="X-Request-ID")] = None,
) -> HealthResponse:
    """Application readiness only; platform evidence is exposed by platform endpoints."""
    response.headers["Cache-Control"] = "no-store"
    return health.snapshot()
