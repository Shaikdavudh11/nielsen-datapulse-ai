"""Bounded read-only introspection of live local PostgreSQL, consumer, and object storage."""

from collections.abc import Callable
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from datapulse.core.database import Database
from datapulse.modules.telemetry.contracts import ConsumerHealth
from datapulse.modules.telemetry.job_models import ProcessingJob
from datapulse.modules.telemetry.models import ConsumerState, Receipt


class ObjectProbe(Protocol):
    def probe_objects(
        self, *, limit: int = 5, max_count: int = 1000
    ) -> tuple[int, tuple[str, ...]]: ...


class LiveStackStats(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stack_mode: Literal["live_local_stack", "standalone_demo"]
    database_configured: bool
    database_ready: bool
    consumer_configured: bool
    consumer_status: str
    object_store_configured: bool
    object_store_ready: bool
    receipt_count: int
    stored_receipt_count: int
    etl_job_count: int
    completed_job_count: int
    failed_job_count: int
    consumer_group_count: int
    object_count: int
    sample_object_keys: tuple[str, ...] = ()


def collect_live_stack_stats(
    database: Database | None,
    *,
    consumer_health: Callable[[], ConsumerHealth] | None = None,
    object_store: ObjectProbe | None = None,
    object_store_configured: bool = False,
) -> LiveStackStats:
    """Safely collect live stack counts without throwing on offline dependencies."""
    db_ready = False
    receipt_count = 0
    stored_receipt_count = 0
    etl_job_count = 0
    completed_job_count = 0
    failed_job_count = 0
    consumer_group_count = 0

    if database is not None:
        try:
            database.check()
            db_ready = True
            with database.transaction() as session:
                receipt_count = int(
                    session.scalar(select(func.count()).select_from(Receipt)) or 0
                )
                stored_receipt_count = int(
                    session.scalar(
                        select(func.count())
                        .select_from(Receipt)
                        .where(Receipt.state == "stored")
                    )
                    or 0
                )
                etl_job_count = int(
                    session.scalar(select(func.count()).select_from(ProcessingJob)) or 0
                )
                completed_job_count = int(
                    session.scalar(
                        select(func.count())
                        .select_from(ProcessingJob)
                        .where(ProcessingJob.state == "completed")
                    )
                    or 0
                )
                failed_job_count = int(
                    session.scalar(
                        select(func.count())
                        .select_from(ProcessingJob)
                        .where(ProcessingJob.state == "failed")
                    )
                    or 0
                )
                consumer_group_count = int(
                    session.scalar(select(func.count()).select_from(ConsumerState)) or 0
                )
        except Exception:
            db_ready = False

    consumer_status = "not_configured"
    if consumer_health is not None:
        try:
            health = consumer_health()
            consumer_status = str(health.status)
        except Exception:
            consumer_status = "unavailable"

    object_store_ready = False
    object_count = 0
    sample_object_keys: tuple[str, ...] = ()
    if object_store is not None:
        try:
            object_count, sample_object_keys = object_store.probe_objects(
                limit=5, max_count=1000
            )
            object_store_ready = True
        except Exception:
            object_store_ready = False

    is_live = db_ready and (
        object_store_ready
        or consumer_status == "ok"
        or receipt_count > 0
        or etl_job_count > 0
    )

    return LiveStackStats(
        stack_mode="live_local_stack" if is_live else "standalone_demo",
        database_configured=database is not None,
        database_ready=db_ready,
        consumer_configured=consumer_health is not None,
        consumer_status=consumer_status,
        object_store_configured=object_store_configured or object_store is not None,
        object_store_ready=object_store_ready,
        receipt_count=receipt_count,
        stored_receipt_count=stored_receipt_count,
        etl_job_count=etl_job_count,
        completed_job_count=completed_job_count,
        failed_job_count=failed_job_count,
        consumer_group_count=consumer_group_count,
        object_count=object_count,
        sample_object_keys=sample_object_keys,
    )
