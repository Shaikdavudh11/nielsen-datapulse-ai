"""Explicit local infrastructure bootstrap. Privileges never enter runtime services."""

import os
from pathlib import Path

import psycopg
from alembic.config import Config
from minio import Minio
from minio.credentials.providers import StaticProvider
from minio.minioadmin import MinioAdmin
from psycopg import sql
from urllib3 import PoolManager, Retry, Timeout

from alembic import command
from datapulse.adapters.kafka import ensure_topics
from datapulse.core.config import Settings
from datapulse.modules.telemetry.contracts import DLQ_TOPIC, TOPIC


def bootstrap() -> None:
    settings = Settings()
    admin_url = os.environ["BOOTSTRAP_DATABASE_URL"]
    saved = os.environ.get("DATAPULSE_DATABASE_URL")
    os.environ["DATAPULSE_DATABASE_URL"] = admin_url
    try:
        command.upgrade(Config(str(Path.cwd() / "alembic.ini")), "head")
    finally:
        if saved is None:
            del os.environ["DATAPULSE_DATABASE_URL"]
        else:
            os.environ["DATAPULSE_DATABASE_URL"] = saved
    with (
        psycopg.connect(admin_url.replace("postgresql+psycopg:", "postgresql:")) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname='datapulse_app'")
        if cursor.fetchone() is None:
            cursor.execute("CREATE ROLE datapulse_app LOGIN")
        cursor.execute(
            sql.SQL("ALTER ROLE datapulse_app PASSWORD {}").format(
                sql.Literal(os.environ["APP_DATABASE_PASSWORD"])
            )
        )
        cursor.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        cursor.execute("GRANT USAGE ON SCHEMA public TO datapulse_app")
        cursor.execute("GRANT SELECT ON alembic_version TO datapulse_app")
        cursor.execute("GRANT SELECT, INSERT ON audit_logs TO datapulse_app")
        cursor.execute("GRANT SELECT, INSERT, UPDATE ON incidents TO datapulse_app")
        cursor.execute("GRANT SELECT, INSERT ON incident_events TO datapulse_app")
        cursor.execute("GRANT SELECT, INSERT, UPDATE ON investigations TO datapulse_app")
        cursor.execute("GRANT SELECT, INSERT, UPDATE ON remediation_actions TO datapulse_app")
        cursor.execute("GRANT SELECT, INSERT ON remediation_action_events TO datapulse_app")
        cursor.execute(
            "GRANT USAGE ON SEQUENCE remediation_action_events_id_seq TO datapulse_app"
        )
        cursor.execute("GRANT SELECT, INSERT ON catalog_graph_versions TO datapulse_app")
        cursor.execute(
            "GRANT SELECT, INSERT, UPDATE ON telemetry_receipts, "
            "telemetry_consumers, telemetry_processing_jobs TO datapulse_app"
        )
        cursor.execute("GRANT SELECT, INSERT ON telemetry_deliveries TO datapulse_app")
        cursor.execute("GRANT USAGE ON SEQUENCE telemetry_deliveries_id_seq TO datapulse_app")
        cursor.execute("GRANT SELECT, INSERT ON telemetry_job_history TO datapulse_app")
        cursor.execute("GRANT USAGE ON SEQUENCE telemetry_job_history_id_seq TO datapulse_app")
    assert settings.object_endpoint and settings.object_access_key and settings.object_secret_key
    root_access, root_secret = os.environ["MINIO_ROOT_USER"], os.environ["MINIO_ROOT_PASSWORD"]
    client = Minio(
        settings.object_endpoint,
        access_key=root_access,
        secret_key=root_secret,
        secure=settings.object_secure,
    )
    if not client.bucket_exists(settings.object_bucket):
        client.make_bucket(settings.object_bucket)
    admin = MinioAdmin(
        endpoint=settings.object_endpoint,
        credentials=StaticProvider(root_access, root_secret),
        secure=settings.object_secure,
        http_client=PoolManager(timeout=Timeout(connect=3, read=10), retries=Retry(total=0)),
    )
    admin.user_add(
        settings.object_access_key.get_secret_value(), settings.object_secret_key.get_secret_value()
    )
    admin.policy_add(
        "datapulse-pipeline",
        policy={
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Action": ["s3:GetBucketLocation", "s3:ListBucket"],
                    "Resource": [f"arn:aws:s3:::{settings.object_bucket}"],
                },
                {
                    "Effect": "Allow",
                    "Action": ["s3:GetObject", "s3:PutObject"],
                    "Resource": [f"arn:aws:s3:::{settings.object_bucket}/processed/*"],
                },
            ],
        },
    )
    admin.policy_set("datapulse-pipeline", user=settings.object_access_key.get_secret_value())
    ensure_topics(settings, (TOPIC, DLQ_TOPIC))
    print("Migrations, runtime grants, private bucket and Kafka topics are ready.")


if __name__ == "__main__":
    try:
        bootstrap()
    except Exception as error:
        raise SystemExit(
            f"Bootstrap failed ({type(error).__name__}); inspect dependency health."
        ) from None
