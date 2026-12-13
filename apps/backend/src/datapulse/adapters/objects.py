from io import BytesIO

from minio import Minio
from minio.error import S3Error
from urllib3 import PoolManager, Retry, Timeout

from datapulse.core.config import Settings


class ObjectStore:
    def __init__(self, settings: Settings) -> None:
        if (
            not settings.object_endpoint
            or not settings.object_access_key
            or not settings.object_secret_key
        ):
            raise ValueError("Object storage configuration is required")
        self.bucket = settings.object_bucket
        self.client = Minio(
            settings.object_endpoint,
            access_key=settings.object_access_key.get_secret_value(),
            secret_key=settings.object_secret_key.get_secret_value(),
            secure=settings.object_secure,
            http_client=PoolManager(
                timeout=Timeout(connect=3, read=5), retries=Retry(total=0), maxsize=4
            ),
        )

    def put(self, key: str, data: bytes) -> None:
        self.client.put_object(
            self.bucket, key, BytesIO(data), len(data), content_type="application/json"
        )

    def get(self, key: str, max_bytes: int = 1024 * 1024) -> bytes:
        try:
            response = self.client.get_object(self.bucket, key)
        except S3Error as error:
            if error.code == "NoSuchKey":
                raise FileNotFoundError("Artifact is missing") from None
            raise
        try:
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError("Artifact exceeds size limit")
            return data
        finally:
            response.close()
            response.release_conn()

    def probe_objects(
        self, *, limit: int = 5, max_count: int = 1000
    ) -> tuple[int, tuple[str, ...]]:
        """Return bounded object count and sample keys without downloading payloads."""
        keys: list[str] = []
        count = 0
        for obj in self.client.list_objects(self.bucket, recursive=True):
            count += 1
            if obj.object_name and len(keys) < limit:
                keys.append(obj.object_name)
            if count >= max_count:
                break
        return count, tuple(keys)
