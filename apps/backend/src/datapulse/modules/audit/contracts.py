from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class AuditCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    actor_id: UUID
    action: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_.]*$")
    resource_type: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    resource_id: UUID
    request_id: UUID


class AuditEvent(AuditCreate):
    id: UUID
    occurred_at: AwareDatetime
