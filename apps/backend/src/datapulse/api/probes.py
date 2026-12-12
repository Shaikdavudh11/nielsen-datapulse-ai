from fastapi import APIRouter, Response

from datapulse.api.dependencies import HealthDependency
from datapulse.core.errors import ERROR_RESPONSES
from datapulse.modules.health.contracts import ProbeResponse

router = APIRouter(prefix="/health", tags=["probes"], responses=ERROR_RESPONSES)


@router.get("/live", response_model=ProbeResponse, operation_id="get_liveness")
async def live(response: Response) -> ProbeResponse:
    response.headers["Cache-Control"] = "no-store"
    return ProbeResponse()


@router.get("/ready", response_model=ProbeResponse, operation_id="get_readiness")
async def ready(response: Response, health: HealthDependency) -> ProbeResponse:
    response.headers["Cache-Control"] = "no-store"
    health.assert_ready()
    return ProbeResponse()
