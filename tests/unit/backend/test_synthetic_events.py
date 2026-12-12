from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.public import AudienceEvent


def test_reproducible_synthetic_events() -> None:
    first = generate_events(20, 42, datetime(2026, 1, 1, tzinfo=UTC))
    assert first == generate_events(20, 42, datetime(2026, 1, 1, tzinfo=UTC))
    assert len({e.event_id for e in first}) == 20
    assert all(e.synthetic and e.source_id.startswith("synthetic-") for e in first)


@pytest.mark.parametrize("count", [0, -1, 10001])
def test_generation_is_bounded(count: int) -> None:
    with pytest.raises(ValueError):
        generate_events(count, 42, datetime.now(UTC))


def test_rejects_private_or_unknown_payloads() -> None:
    event = generate_events(1, 1, datetime.now(UTC))[0].model_dump()
    for change in [
        {"schema_version": 2},
        {"schema_version": True},
        {"synthetic": 1},
        {"synthetic": False},
        {"email": "private"},
        {"event_timestamp": datetime(2026, 1, 1)},
        {"source_id": "real-source"},
    ]:
        with pytest.raises(ValidationError):
            AudienceEvent.model_validate(event | change)


def test_version_and_synthetic_marker_are_required():
    event = generate_events(1, 1, datetime.now(UTC))[0].model_dump()
    for field in ["schema_version", "synthetic"]:
        missing = dict(event)
        del missing[field]
        with pytest.raises(ValidationError):
            AudienceEvent.model_validate(missing)
