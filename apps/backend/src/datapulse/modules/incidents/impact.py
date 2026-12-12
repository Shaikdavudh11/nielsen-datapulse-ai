"""Deterministic downstream reachability; paths imply risk, never an inferred outage."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from datapulse.modules.catalog.public import DependencyGraph

ObservedState = Literal[
    "observed_failure", "observed_recovery", "observed_healthy", "potential_impact"
]


class ImpactNode(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    component: str
    state: ObservedState
    paths: list[list[str]]
    evidence_ids: list[str]


class ImpactReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    graph_version: int
    graph_digest: str
    complete_graph: bool
    affected: list[ImpactNode]


def compute_impact(
    graph: DependencyGraph,
    failing: set[str],
    states: dict[str, ObservedState],
    evidence: dict[str, list[str]],
) -> ImpactReport:
    paths: dict[str, list[list[str]]] = {}
    for origin in sorted(failing):
        for component, path in graph.paths_from(origin).items():
            if component != origin:
                paths.setdefault(component, []).append(path)
    return ImpactReport(
        graph_version=graph.version,
        graph_digest=graph.digest(),
        complete_graph=graph.complete,
        affected=[
            ImpactNode(
                component=node,
                state=states.get(node, "potential_impact"),
                paths=paths[node],
                evidence_ids=sorted(set(evidence.get(node, []))),
            )
            for node in sorted(paths)
        ],
    )
