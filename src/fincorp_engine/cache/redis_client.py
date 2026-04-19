from redis.asyncio import ConnectionPool, Redis

from fincorp_engine.settings import get_settings


class RedisClient:
    def __init__(self) -> None:
        self._pool: ConnectionPool | None = None
        self._client: Redis | None = None

    async def connect(self) -> None:
        if self._client is not None:
            return

        settings = get_settings()
        self._pool = ConnectionPool.from_url(
            settings.redis_url,
            max_connections=settings.redis_max_connections,
            socket_timeout=settings.redis_socket_timeout_seconds,
            decode_responses=True,
        )
        self._client = Redis(connection_pool=self._pool)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
        if self._pool is not None:
            await self._pool.disconnect()

        self._client = None
        self._pool = None

    async def ping(self) -> bool:
        try:
            client = await self._get_client()
            return bool(await client.ping())
        except Exception:
            return False

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> bool:
        client = await self._get_client()
        if ttl_seconds is None:
            return bool(await client.set(name=key, value=value))
        return bool(await client.set(name=key, value=value, ex=ttl_seconds))

    async def get(self, key: str) -> str | None:
        client = await self._get_client()
        result = await client.get(name=key)
        if result is None:
            return None
        return str(result)

    async def increment_with_expiry(self, key: str, ttl_seconds: int) -> int:
        client = await self._get_client()
        value = int(await client.incr(name=key))
        if value == 1:
            await client.expire(name=key, time=ttl_seconds)
        return value

    async def ttl(self, key: str) -> int:
        client = await self._get_client()
        value = int(await client.ttl(name=key))
        return value

    async def _get_client(self) -> Redis:
        if self._client is None:
            await self.connect()
        assert self._client is not None
        return self._client


redis_client = RedisClient()
