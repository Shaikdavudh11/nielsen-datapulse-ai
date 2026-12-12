"""Small validated DAG; no graph database or third-party graph runtime required."""

import json
from collections import deque
from hashlib import sha256
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Node(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    kind: Literal["source", "kafka", "consumer", "etl", "dataset", "downstream"]


class Edge(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source: str
    target: str


class DependencyGraph(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    pipeline: Literal["synthetic-audience-v1"] = "synthetic-audience-v1"
    version: int = Field(ge=1, le=2147483647, strict=True)
    complete: bool = True
    nodes: tuple[Node, ...] = Field(min_length=1, max_length=64)
    edges: tuple[Edge, ...] = Field(max_length=256)

    @model_validator(mode="after")
    def valid_dag(self) -> Self:
        names = {n.id for n in self.nodes}
        pairs = {(e.source, e.target) for e in self.edges}
        if len(names) != len(self.nodes) or len(pairs) != len(self.edges):
            raise ValueError("Duplicate graph node or edge")
        degrees = dict.fromkeys(names, 0)
        children: dict[str, list[str]] = {name: [] for name in names}
        for source, target in pairs:
            if source == target or source not in names or target not in names:
                raise ValueError("Invalid dependency endpoint")
            degrees[target] += 1
            children[source].append(target)
        queue = deque(n for n in names if degrees[n] == 0)
        visited = 0
        while queue:
            node = queue.popleft()
            visited += 1
            for child in children[node]:
                degrees[child] -= 1
                if degrees[child] == 0:
                    queue.append(child)
        if visited != len(names):
            raise ValueError("Dependency graph contains a cycle")
        return self

    def canonical(self) -> dict[str, object]:
        return dict(
            pipeline=self.pipeline,
            version=self.version,
            complete=self.complete,
            nodes=[n.model_dump() for n in sorted(self.nodes, key=lambda n: n.id)],
            edges=[e.model_dump() for e in sorted(self.edges, key=lambda e: (e.source, e.target))],
        )

    def digest(self) -> str:
        return sha256(
            json.dumps(self.canonical(), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def paths_from(self, origin: str) -> dict[str, list[str]]:
        if origin not in {n.id for n in self.nodes}:
            raise ValueError("Unknown graph origin")
        children: dict[str, list[str]] = {n.id: [] for n in self.nodes}
        for edge in self.edges:
            children[edge.source].append(edge.target)
        paths, queue = {origin: [origin]}, deque([origin])
        while queue:
            node = queue.popleft()
            for child in sorted(children[node]):
                if child not in paths:
                    paths[child] = [*paths[node], child]
                    queue.append(child)
        return paths


def default_graph() -> DependencyGraph:
    names = ("source", "kafka", "consumer", "etl", "dataset", "downstream-service")
    return DependencyGraph.model_validate(
        dict(
            version=1,
            nodes=[
                dict(id=name, kind="downstream" if name == "downstream-service" else name)
                for name in names
            ],
            edges=[dict(source=a, target=b) for a, b in zip(names, names[1:], strict=False)],
        )
    )
