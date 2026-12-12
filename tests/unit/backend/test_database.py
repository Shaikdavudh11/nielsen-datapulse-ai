from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.main import create_app


@pytest.mark.parametrize("url", ["sqlite:///test.db", "postgresql://localhost/db", "bad"])
def test_rejects_non_postgres_driver(url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(database_url=url)


def test_database_secret_is_redacted() -> None:
    settings = Settings(database_url="postgresql+psycopg://u:canary@localhost/db")
    assert "canary" not in repr(settings)
    assert "canary" not in settings.model_dump_json()


def test_pool_is_bounded_without_opening_connections() -> None:
    database = Database(Settings(database_url="postgresql+psycopg://u@localhost/db"))
    assert database.engine.pool.size() == 5
    database.close()


def test_production_database_requires_verified_tls() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            cors_origins=["https://example.com"],
            database_url="postgresql+psycopg://u@localhost/db",
        )


def test_database_probe_is_separate_and_safe() -> None:
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/database").status_code == 503
        database = Mock()
        app.state.database = database
        database.check.side_effect = OperationalError("secret", {}, Exception("canary"))
        response = client.get("/health/database")
        assert response.status_code == 503
        assert "canary" not in response.text
        database.check.side_effect = None
        assert client.get("/health/database").status_code == 200
