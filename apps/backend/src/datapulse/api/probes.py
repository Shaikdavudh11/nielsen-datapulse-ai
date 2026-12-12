from fastapi import APIRouter, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from datapulse.api.dependencies import HealthDependency
from datapulse.core.errors import ERROR_RESPONSES, ApplicationError
from datapulse.modules.health.contracts import ProbeResponse
from datapulse.modules.telemetry.public import ConsumerHealth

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


@router.get("/database", response_model=ProbeResponse, operation_id="get_database_health")
def database_health(request: Request, response: Response) -> ProbeResponse:
    response.headers["Cache-Control"] = "no-store"
    database = getattr(request.app.state, "database", None)
    try:
        if database is None:
            raise ApplicationError("database_unavailable", "Database is not ready.")
        database.check()
    except SQLAlchemyError:
        raise ApplicationError("database_unavailable", "Database is not ready.") from None
    return ProbeResponse()


@router.get("/consumer", response_model=ConsumerHealth, operation_id="get_consumer_health")
def consumer_health(request: Request, response: Response) -> ConsumerHealth:
    response.headers["Cache-Control"] = "no-store"
    health_query = getattr(request.app.state, "consumer_health", None)
    try:
        if health_query is None:
            raise ApplicationError("consumer_unavailable", "Consumer monitoring is not configured.")
        result: ConsumerHealth = health_query()
    except SQLAlchemyError:
        raise ApplicationError(
            "consumer_unavailable", "Consumer monitoring is unavailable."
        ) from None
    if result.status != "ok":
        raise ApplicationError("consumer_unavailable", "Consumer is not healthy or is stale.")
    return result
