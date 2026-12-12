from unittest.mock import patch

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from datapulse.modules.catalog.models import GraphVersion
from datapulse.modules.catalog.public import GraphService, default_graph


def test_versioned_registration_is_idempotent_and_conflicts_do_not_overwrite(database):
    db, _, _ = database
    service, graph = GraphService(db), default_graph()
    assert service.register(graph) == service.register(graph) == graph.digest()
    assert service.get().canonical() == graph.canonical()
    with pytest.raises(ValueError):
        service.register(graph.model_copy(update={"complete": False}))
    new = graph.model_copy(update={"version": 2, "complete": False})
    service.register(new)
    assert service.get(1).digest() == graph.digest()
    assert service.get(2).digest() == new.digest()
    with db.transaction() as session:
        assert session.scalar(select(func.count()).select_from(GraphVersion)) == 2


def test_graph_audit_failure_rolls_back(database):
    db, _, _ = database
    graph = default_graph().model_copy(update={"version": 3})
    with (
        patch("datapulse.modules.catalog.service.record_event", side_effect=RuntimeError()),
        pytest.raises(RuntimeError),
    ):
        GraphService(db).register(graph)
    with pytest.raises(KeyError):
        GraphService(db).get(3)


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE catalog_graph_versions SET version=99",
        "DELETE FROM catalog_graph_versions",
        "TRUNCATE catalog_graph_versions",
    ],
)
def test_graph_versions_are_immutable(database, sql):
    db, _, _ = database
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(text(sql))
