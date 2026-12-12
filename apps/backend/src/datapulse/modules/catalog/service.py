from uuid import NAMESPACE_URL, uuid5

from datapulse.core.database import Database
from datapulse.modules.audit.public import AuditCreate, record_event
from datapulse.modules.catalog.graph import DependencyGraph
from datapulse.modules.catalog.repository import GraphRepository

ACTOR = uuid5(NAMESPACE_URL, "datapulse:local-system:graph-operator")


class GraphService:
    def __init__(self, database: Database) -> None:
        self.database = database

    def register(self, graph: DependencyGraph) -> str:
        with self.database.transaction() as session:
            repo = GraphRepository(session)
            inserted = repo.register(graph)
            row = repo.get(graph.version)
            if row.digest != graph.digest():
                raise ValueError("Graph version already has different content")
            if inserted:
                record_event(
                    session,
                    AuditCreate(
                        actor_id=ACTOR,
                        action="catalog.graph_registered",
                        resource_type="dependency_graph",
                        resource_id=inserted,
                        request_id=inserted,
                    ),
                )
            return row.digest

    def get(self, version: int = 1) -> DependencyGraph:
        with self.database.transaction() as session:
            row = GraphRepository(session).get(version)
            graph = DependencyGraph.model_validate(row.document)
            if graph.digest() != row.digest or graph.version != row.version:
                raise ValueError("Graph integrity check failed")
            return graph
