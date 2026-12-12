"""Submit, inspect and execute explicit dataset manifests using runtime credentials."""

import argparse
import json
import sys
from uuid import UUID

from datapulse.adapters.objects import ObjectStore
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.modules.telemetry.etl import DatasetRequest
from datapulse.modules.telemetry.jobs import JobRepository, JobUnavailable
from datapulse.modules.telemetry.processing import DatasetService


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("submit", help="Read a dataset manifest JSON from standard input")
    for name in ("show", "run"):
        commands.add_parser(name).add_argument("job_id", type=UUID)
    args = parser.parse_args()
    database = None
    try:
        settings = Settings()
        database = Database(settings)
        jobs = JobRepository(database)
        if args.command == "submit":
            raw = sys.stdin.buffer.read(65537)
            if len(raw) > 65536:
                raise ValueError("Manifest is too large")
            job_id = jobs.submit(DatasetRequest.model_validate_json(raw))
            result = jobs.inspect(job_id)
        elif args.command == "run":
            result = DatasetService(jobs, ObjectStore(settings)).run(args.job_id)
        else:
            result = jobs.inspect(args.job_id)
        print(json.dumps(result, sort_keys=True))
        if result["state"] == "failed":
            raise SystemExit(1)
        if result["state"] == "retrying":
            raise SystemExit(2)
    except JobUnavailable:
        raise SystemExit("Job is claimed or retry is not due; inspect its state.") from None
    except Exception:
        raise SystemExit(
            "ETL command failed; check manifest, job ID and dependency health."
        ) from None
    finally:
        if database is not None:
            database.close()


if __name__ == "__main__":
    main()
