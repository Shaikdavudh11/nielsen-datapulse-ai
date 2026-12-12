import pytest
from datapulse.core.config import Settings
from datapulse.main import create_app
from pydantic import ValidationError


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://*.example.com",
        "http://localhost:3000/",
        "https://example.com/api",
        "https://user:password@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "ftp://example.com",
        "http://localhost:99999",
        "https://example.com bad",
        "https://example.com?",
        "https://example.com#",
    ],
)
def test_invalid_cors_origins_are_rejected(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(cors_origins=[origin])


def test_production_requires_https_and_hides_docs() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production")
    settings = Settings(
        environment="production", cors_origins=["https://app.example.com"]
    )
    assert settings.expose_docs is False


def test_settings_read_and_validate_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATAPULSE_ENVIRONMENT", "test")
    monkeypatch.setenv("DATAPULSE_CORS_ORIGINS", '["http://localhost:4444"]')
    settings = Settings()
    assert settings.environment == "test"
    assert settings.cors_origins == ["http://localhost:4444"]
    monkeypatch.setenv("DATAPULSE_LOG_LEVEL", "not-a-level")
    with pytest.raises(ValidationError):
        Settings()


@pytest.mark.parametrize(
    "value", ['["https://user:secret-canary@example.com"]', "secret-canary"]
)
def test_startup_configuration_errors_do_not_echo_values(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("DATAPULSE_CORS_ORIGINS", value)
    with pytest.raises(RuntimeError) as error:
        create_app()
    assert "Invalid DATAPULSE configuration" in str(error.value)
    assert "secret-canary" not in str(error.value)
