from fastapi import APIRouter
from fastapi.responses import JSONResponse

from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.db import engine as db_engine

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def readiness() -> dict[str, str]:
    return {"status": "ready"}


@router.get("/db")
async def db_readiness() -> JSONResponse:
    is_healthy = await db_engine.check_database_connection()
    status_code = 200 if is_healthy else 503
    payload = {"status": "ready" if is_healthy else "not_ready", "service": "database"}

    return JSONResponse(status_code=status_code, content=payload)


@router.get("/cache")
async def cache_readiness() -> JSONResponse:
    is_healthy = await redis_client.ping()
    status_code = 200 if is_healthy else 503
    payload = {"status": "ready" if is_healthy else "not_ready", "service": "cache"}

    return JSONResponse(status_code=status_code, content=payload)
