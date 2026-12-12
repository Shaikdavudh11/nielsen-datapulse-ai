from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from datapulse.modules.audit.public import AuditCreate, AuditService


def command(**changes: object) -> AuditCreate:
    return AuditCreate.model_validate(
        dict(
            actor_id=uuid4(),
            action="pipeline.created",
            resource_type="pipeline",
            resource_id=uuid4(),
            request_id=uuid4(),
            **changes,
        )
    )


def test_service_records_immutable_utc_event() -> None:
    store = Mock()
    event = AuditService(store).record(command())
    store.append.assert_called_once_with(event)
    assert event.occurred_at.utcoffset().total_seconds() == 0
    with pytest.raises(ValidationError):
        event.action = "changed"
    store.get.return_value = event
    assert AuditService(store).get(event.id) == event


@pytest.mark.parametrize("changes", [{"password": "canary"}, {"occurred_at": "yesterday"}])
def test_audit_rejects_extra_payload(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        command(**changes)


def test_invalid_action_is_rejected() -> None:
    values = command().model_dump()
    values["action"] = "arbitrary free text with sensitive content"
    with pytest.raises(ValidationError):
        AuditCreate.model_validate(values)


def test_repository_failure_propagates_for_workflow_rollback() -> None:
    store = Mock()
    store.append.side_effect = RuntimeError("storage failed")
    with pytest.raises(RuntimeError):
        AuditService(store).record(command())
