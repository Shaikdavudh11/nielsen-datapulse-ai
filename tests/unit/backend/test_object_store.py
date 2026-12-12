from unittest.mock import Mock, patch

import pytest

from datapulse.adapters.objects import ObjectStore
from datapulse.core.config import Settings


def test_object_response_is_closed_on_failed_read():
    with patch("datapulse.adapters.objects.Minio") as factory:
        response = Mock()
        response.read.side_effect = TimeoutError()
        factory.return_value.get_object.return_value = response
        store = ObjectStore(
            Settings(
                object_endpoint="localhost:9000",
                object_access_key="test-user",
                object_secret_key="test-canary",
            )
        )
        with pytest.raises(TimeoutError):
            store.get("processed/test.json")
        response.close.assert_called_once()
        response.release_conn.assert_called_once()


def test_oversized_object_is_bounded_and_closed():
    with patch("datapulse.adapters.objects.Minio") as factory:
        response = Mock()
        response.read.return_value = b"12345"
        factory.return_value.get_object.return_value = response
        store = ObjectStore(
            Settings(
                object_endpoint="localhost:9000",
                object_access_key="test-user",
                object_secret_key="test-canary",
            )
        )
        with pytest.raises(ValueError):
            store.get("processed/test.json", max_bytes=4)
        response.read.assert_called_once_with(5)
        response.close.assert_called_once()
        response.release_conn.assert_called_once()
