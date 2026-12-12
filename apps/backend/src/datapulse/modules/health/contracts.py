from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ProbeResponse(BaseModel):
    status: Literal["ok"] = "ok"


class HealthCheck(BaseModel):
    name: Literal["application"] = "application"
    status: Literal["ok"] = "ok"


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: Literal["development", "test", "production"]
    checked_at: datetime
    scope: Literal["application"] = "application"
    checks: list[HealthCheck]
