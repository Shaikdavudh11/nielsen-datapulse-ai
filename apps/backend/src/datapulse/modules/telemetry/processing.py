"""One bounded dataset attempt. Scheduling and composition remain in the backend."""

import logging
from collections.abc import Callable
from hashlib import sha256
from time import monotonic
from typing import Any, Protocol
from uuid import UUID

from datapulse.modules.telemetry.contracts import AudienceEvent, ProcessedEvent
from datapulse.modules.telemetry.etl import InputInvalid, dataset_key, transform
from datapulse.modules.telemetry.jobs import JobRepository

logger = logging.getLogger("datapulse.etl")


class DatasetArtifacts(Protocol):
    def get(self, key: str, max_bytes: int = 1024 * 1024) -> bytes: ...
    def put(self, key: str, data: bytes) -> None: ...


class DatasetService:
    def __init__(
        self,
        jobs: JobRepository,
        objects: DatasetArtifacts,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.jobs, self.objects, self.clock = jobs, objects, clock

    def run(self, job_id: UUID) -> dict[str, Any]:
        claim = self.jobs.claim(job_id)
        if claim is None:
            return self.jobs.inspect(job_id)
        request, token = claim
        logger.info("etl.started", extra={"job_id": str(job_id)})
        deadline = self.clock() + 60

        def check_budget() -> None:
            if self.clock() >= deadline:
                raise TimeoutError("Attempt budget exceeded")

        try:
            events = []
            for key, digest in self.jobs.inputs(request):
                check_budget()
                try:
                    data = self.objects.get(key, max_bytes=65536)
                    event = ProcessedEvent.model_validate_json(data)
                except (ValueError, FileNotFoundError):
                    raise InputInvalid("invalid_artifact") from None
                original = AudienceEvent.model_validate(
                    event.model_dump(exclude={"processing_timestamp"})
                )
                if sha256(original.model_dump_json().encode()).hexdigest() != digest:
                    raise InputInvalid("digest_mismatch")
                events.append(event)
            data = transform(request, events)
            key, digest = dataset_key(job_id, data)
            check_budget()
            self.objects.put(key, data)
            check_budget()
        except InputInvalid as error:
            self.jobs.finish(job_id, token, code=error.code, permanent=True)
        except Exception:
            # Dependencies may raise driver-specific exceptions; retries are always bounded.
            # If this transition also fails, the lease enables recovery after database repair.
            self.jobs.finish(job_id, token, code="dependency_failure")
        else:
            # An ambiguous commit must leave recovery to the persisted state/lease.
            self.jobs.finish(job_id, token, key=key, digest=digest)
        result = self.jobs.inspect(job_id)
        logger.log(
            logging.ERROR if result["state"] == "failed" else logging.INFO,
            "etl.finished",
            extra={"job_id": str(job_id), "state": result["state"]},
        )
        return result
