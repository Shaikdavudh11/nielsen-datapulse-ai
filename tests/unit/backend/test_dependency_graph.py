import pytest
from pydantic import ValidationError

from datapulse.modules.catalog.public import DependencyGraph, default_graph
from datapulse.modules.incidents.public import compute_impact


def graph(edges, complete=True):
    return DependencyGraph.model_validate(
        dict(
            version=2,
            complete=complete,
            nodes=[dict(id=n, kind="dataset") for n in ("a", "b", "c", "d", "isolated")],
            edges=[dict(source=a, target=b) for a, b in edges],
        )
    )


def test_linear_pipeline_and_impacts_distinguish_evidence_from_risk():
    g = default_graph()
    assert g.paths_from("source")["downstream-service"] == [
        "source",
        "kafka",
        "consumer",
        "etl",
        "dataset",
        "downstream-service",
    ]
    result = compute_impact(
        g,
        {"consumer"},
        {"etl": "observed_failure", "dataset": "observed_healthy"},
        {"etl": ["etl-event"]},
    )
    states = {n.component: n.state for n in result.affected}
    assert states == {
        "etl": "observed_failure",
        "dataset": "observed_healthy",
        "downstream-service": "potential_impact",
    }
    assert result.graph_digest == g.digest()
    assert result.affected[1].evidence_ids == []  # downstream service is risk only


def test_diamond_branches_and_multiple_origins_are_deduplicated():
    g = graph([("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")], complete=False)
    result = compute_impact(g, {"a", "b"}, {}, {})
    assert [n.component for n in result.affected] == ["b", "c", "d"]
    assert next(n for n in result.affected if n.component == "d").paths == [
        ["a", "b", "d"],
        ["b", "d"],
    ]
    assert not result.complete_graph
    assert g.paths_from("isolated") == {"isolated": ["isolated"]}
    reordered = DependencyGraph(
        version=g.version,
        complete=False,
        nodes=tuple(reversed(g.nodes)),
        edges=tuple(reversed(g.edges)),
    )
    assert reordered.digest() == g.digest()
    assert reordered.paths_from("a") == g.paths_from("a")


@pytest.mark.parametrize(
    "edges", [[("a", "a")], [("a", "missing")], [("a", "b"), ("b", "a")], [("a", "b"), ("a", "b")]]
)
def test_invalid_graph_rejected(edges):
    with pytest.raises(ValidationError):
        graph(edges)


def test_duplicate_nodes_and_unknown_traversal_rejected():
    g = default_graph()
    with pytest.raises(ValidationError):
        DependencyGraph(version=2, nodes=(g.nodes[0], g.nodes[0]), edges=())
    with pytest.raises(ValueError):
        g.paths_from("unknown")
