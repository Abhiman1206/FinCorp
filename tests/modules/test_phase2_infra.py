import asyncio
import os

from sqlalchemy import text

from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.db.engine import dispose_engine, get_engine, init_engine

RUN_INTEGRATION = os.getenv("FINCORP_RUN_INTEGRATION", "0") == "1"


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()


def test_database_connectivity_smoke() -> None:
    if not RUN_INTEGRATION:
        return

    async def _run_db_check() -> None:
        init_engine()
        engine = get_engine()
        async with engine.connect() as connection:
            result = await connection.execute(text("SELECT 1"))
            assert result.scalar_one() == 1
        await dispose_engine()

    _run(_run_db_check())


def test_redis_read_write_smoke() -> None:
    if not RUN_INTEGRATION:
        return

    async def _run_redis_check() -> None:
        await redis_client.connect()
        assert await redis_client.ping() is True
        assert await redis_client.set("phase2:test", "ok", ttl_seconds=30) is True
        assert await redis_client.get("phase2:test") == "ok"
        await redis_client.close()

    _run(_run_redis_check())
