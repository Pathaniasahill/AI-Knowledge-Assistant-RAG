import asyncio
from collections.abc import Callable

from minio import Minio
from qdrant_client import QdrantClient
from redis import Redis
from sqlalchemy import create_engine, text
from urllib3 import PoolManager, Timeout

from app.core.config import Settings


class InfrastructureHealth:
    """Connectivity checks only; no application model queries or schema mutation."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _postgres(self) -> None:
        engine = create_engine(self.settings.database_url, connect_args={"connect_timeout": 2})
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        finally:
            engine.dispose()

    def _redis(self) -> None:
        with Redis.from_url(
            self.settings.redis_url, socket_connect_timeout=2, socket_timeout=2
        ) as r:
            r.ping()

    def _qdrant(self) -> None:
        client = QdrantClient(
            url=self.settings.qdrant_url,
            api_key=self.settings.qdrant_api_key.get_secret_value() or None,
            timeout=2,
            check_compatibility=False,
        )
        try:
            client.get_collections()
        finally:
            client.close()

    def _minio(self) -> None:
        http = PoolManager(timeout=Timeout(connect=2, read=2), retries=False)
        client = Minio(
            self.settings.minio_endpoint,
            access_key=self.settings.minio_access_key.get_secret_value(),
            secret_key=self.settings.minio_secret_key.get_secret_value(),
            secure=self.settings.minio_secure,
            http_client=http,
        )
        try:
            if not client.bucket_exists(self.settings.minio_bucket_name):
                raise RuntimeError("Document bucket has not been initialized")
        finally:
            http.clear()

    async def check(self) -> dict[str, bool]:
        async def probe(check: Callable[[], None]) -> bool:
            try:
                await asyncio.wait_for(asyncio.to_thread(check), timeout=5)
                return True
            except Exception:
                # Exception details can contain infrastructure credentials/addresses.
                return False

        checks = {
            "postgres": self._postgres,
            "redis": self._redis,
            "qdrant": self._qdrant,
            "minio": self._minio,
        }
        values = await asyncio.gather(*(probe(check) for check in checks.values()))
        return dict(zip(checks, values, strict=True))
