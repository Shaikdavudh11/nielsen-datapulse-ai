"""Bounded local investigation configuration; live provider use is opt-in."""

from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class InvestigationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    provider: Literal["offline", "openai"] = "offline"
    live_enabled: bool = False
    model: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9._-]{1,80}$")
    input_usd_per_million: Decimal | None = Field(default=None, gt=0)
    output_usd_per_million: Decimal | None = Field(default=None, gt=0)
    max_cost_usd: Decimal = Field(default=Decimal("0.02"), gt=0, le=1)
    max_rounds: int = Field(default=3, ge=1, le=4, strict=True)
    max_tool_calls: int = Field(default=8, ge=4, le=12, strict=True)
    deadline_seconds: int = Field(default=30, ge=5, le=120, strict=True)
    provider_timeout_seconds: int = Field(default=8, ge=1, le=20, strict=True)
    max_output_tokens: int = Field(default=1024, ge=128, le=2048, strict=True)
    max_input_bytes: int = Field(default=24576, ge=4096, le=65536, strict=True)
    kubernetes_enabled: bool = False

    @model_validator(mode="after")
    def explicit_live_settings(self) -> Self:
        if self.provider == "openai" and not (
            self.live_enabled
            and self.model
            and self.input_usd_per_million
            and self.output_usd_per_million
        ):
            raise ValueError("Live mode requires explicit opt-in, model and reviewed token prices")
        return self
