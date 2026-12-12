import json
import logging

from datapulse.core.logging import JsonFormatter


def test_json_formatter_limits_fields_and_omits_exception_details() -> None:
    record = logging.LogRecord(
        "datapulse.http", logging.ERROR, __file__, 1, "request.failed", (), None
    )
    record.request_id = "correlation-id"
    record.error_type = "RuntimeError"
    record.authorization = "secret-canary"
    record.exc_info = (RuntimeError, RuntimeError("secret-canary"), None)
    result = JsonFormatter().format(record)
    parsed = json.loads(result)
    assert parsed["event"] == "request.failed"
    assert parsed["request_id"] == "correlation-id"
    assert "secret-canary" not in result
    assert "authorization" not in parsed
