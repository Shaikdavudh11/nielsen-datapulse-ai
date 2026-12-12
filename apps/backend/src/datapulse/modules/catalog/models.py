from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from datapulse.core.database import Base


class GraphVersion(Base):
    __tablename__ = "catalog_graph_versions"
    __table_args__ = (
        UniqueConstraint("pipeline", "version", name="uq_catalog_graph_version"),
        CheckConstraint("version > 0", name="graph_version_positive"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    pipeline: Mapped[str] = mapped_column(String(64))
    version: Mapped[int]
    digest: Mapped[str] = mapped_column(String(64))
    document: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
