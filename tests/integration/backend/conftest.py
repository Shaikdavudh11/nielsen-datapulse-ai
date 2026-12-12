"""Explicitly opted-in disposable PostgreSQL fixture shared by integration suites."""

import os
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy.engine import make_url

from alembic import command
from datapulse.core.config import Settings
from datapulse.core.database import Database


@pytest.fixture(scope="module")
def database():
    url = os.environ.get("DATAPULSE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set DATAPULSE_TEST_DATABASE_URL for disposable PostgreSQL tests")
    if (
        not (make_url(url).database or "").startswith("datapulse_test_")
        or os.environ.get("DATAPULSE_ALLOW_TEST_RESET") != "1"
    ):
        pytest.fail("Refusing reset: require datapulse_test_ name and DATAPULSE_ALLOW_TEST_RESET=1")
    config = Config(str(Path(__file__).resolve().parents[3] / "apps/backend/alembic.ini"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATAPULSE_DATABASE_URL", url)
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        db = Database(Settings(database_url=url))
        yield db, config, url
        db.close()
