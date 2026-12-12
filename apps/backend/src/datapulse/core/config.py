"""Validated environment configuration; never implicitly load an environment file."""

from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

from datapulse.core.investigation_config import InvestigationConfig
from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.core.root_cause_config import RootCausePolicy


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DATAPULSE_", frozen=True, hide_input_in_errors=True
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    docs_enabled: bool | None = None
    investigation: InvestigationConfig = Field(default_factory=InvestigationConfig)
    openai_api_key: SecretStr | None = None
    root_cause: RootCausePolicy = Field(default_factory=RootCausePolicy)
    reliability: ReliabilityPolicy = Field(default_factory=ReliabilityPolicy)
    metrics_enabled: bool = False
    otlp_logs_endpoint: str | None = None
    kafka_bootstrap_servers: str | None = None
    kafka_group: str = Field(default="datapulse-audience-v1", pattern=r"^[a-z0-9-]{1,80}$")
    object_endpoint: str | None = None
    object_access_key: SecretStr | None = None
    object_secret_key: SecretStr | None = None
    object_bucket: str = Field(default="datapulse-processed", pattern=r"^[a-z][a-z0-9-]{2,62}$")
    object_secure: bool = False
    database_url: SecretStr | None = None
    database_pool_size: int = Field(default=5, ge=1, le=20)
    database_pool_timeout: int = Field(default=3, ge=1, le=30)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            url = make_url(value.get_secret_value())
            if url.drivername != "postgresql+psycopg" or not url.database or not url.host:
                raise ValueError
        except Exception:
            raise ValueError(
                "Database URL must use postgresql+psycopg with host and database"
            ) from None
        return value

    @field_validator("otlp_logs_endpoint")
    @classmethod
    def validate_otlp_endpoint(cls, value: str | None) -> str | None:
        if value is not None:
            parsed = urlsplit(value)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
                or parsed.path != "/otlp/v1/logs"
            ):
                raise ValueError("Require an OTLP logs URL without credentials or query parameters")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            parsed = urlsplit(origin)
            try:
                port = parsed.port
            except ValueError as error:
                raise ValueError("CORS origins require a valid port") from error
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
                or "*" in origin
                or any(char.isspace() for char in origin)
                or (port is not None and not 1 <= port <= 65535)
                or origin != f"{parsed.scheme}://{parsed.netloc}"
            ):
                raise ValueError("CORS origins must be exact HTTP(S) origins without credentials")
        return list(dict.fromkeys(origins))

    @model_validator(mode="after")
    def validate_environment(self) -> Self:
        if self.investigation.provider == "openai" and not self.openai_api_key:
            raise ValueError("Live investigation requires DATAPULSE_OPENAI_API_KEY")
        if self.environment == "production" and (
            not self.cors_origins
            or any(not origin.startswith("https://") for origin in self.cors_origins)
        ):
            raise ValueError("Production requires explicit HTTPS CORS origins")
        if self.database_url and self.environment == "production":
            url = make_url(self.database_url.get_secret_value())
            if url.query.get("sslmode") != "verify-full":
                raise ValueError("Production database connections require sslmode=verify-full")
        if self.environment == "production" and (
            self.kafka_bootstrap_servers or self.object_endpoint
        ):
            raise ValueError(
                "Synthetic streaming requires a separate hosted security specification"
            )
        if self.object_endpoint:
            endpoint = urlsplit("//" + self.object_endpoint)
            if not endpoint.hostname or endpoint.path or endpoint.username or endpoint.query:
                raise ValueError("Object endpoint must be a host and optional port")
            if not self.object_access_key or not self.object_secret_key:
                raise ValueError("Object storage credentials are required")
        return self

    @property
    def expose_docs(self) -> bool:
        return (
            self.docs_enabled if self.docs_enabled is not None else self.environment != "production"
        )
