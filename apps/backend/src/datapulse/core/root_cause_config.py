from pydantic import BaseModel, ConfigDict, Field


class RootCausePolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    before_seconds: int = Field(default=300, ge=10, le=3600, strict=True)
    after_seconds: int = Field(default=120, ge=0, le=600, strict=True)
    cpu_cores_threshold: float = Field(default=0.8, gt=0, le=64)
    memory_ratio_threshold: float = Field(default=0.9, gt=0, le=1)
    observability_enabled: bool = False
    kubernetes_enabled: bool = False
