from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from datapulse.modules.catalog.graph import DependencyGraph
from datapulse.modules.catalog.models import GraphVersion


class GraphRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def register(self, graph: DependencyGraph) -> UUID | None:
        return self.session.scalar(
            insert(GraphVersion)
            .values(
                id=uuid4(),
                pipeline=graph.pipeline,
                version=graph.version,
                digest=graph.digest(),
                document=graph.canonical(),
                created_at=func.clock_timestamp(),
            )
            .on_conflict_do_nothing(constraint="uq_catalog_graph_version")
            .returning(GraphVersion.id)
        )

    def get(self, version: int) -> GraphVersion:
        row = self.session.scalar(
            select(GraphVersion).where(
                GraphVersion.pipeline == "synthetic-audience-v1",
                GraphVersion.version == version,
            )
        )
        if row is None:
            raise KeyError("Graph version is not registered")
        return row
