from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app

from fincorp_engine.api.router import api_router
from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.db.engine import dispose_engine, init_engine
from fincorp_engine.observability.telemetry import record_http_request, setup_tracing
from fincorp_engine.orchestrator.error_registry import ErrorCode
from fincorp_engine.settings import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    setup_tracing()
    init_engine()
    await redis_client.connect()

    try:
        yield
    finally:
        await redis_client.close()
        await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.api_title, version=settings.api_version, lifespan=lifespan)

    @app.middleware("http")
    async def telemetry_middleware(request: Request, call_next):
        started = perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            if settings.observability_metrics_enabled:
                record_http_request(
                    method=request.method,
                    route=request.url.path,
                    status_code=status_code,
                    elapsed_seconds=perf_counter() - started,
                )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: object, exc: RequestValidationError) -> JSONResponse:
        errors: list[dict[str, str]] = []
        has_missing = False

        for item in exc.errors():
            loc = item.get("loc", ())
            field_loc = [str(part) for part in loc if part != "body"]
            field_name = ".".join(field_loc)
            err_type = str(item.get("type", ""))
            if err_type == "missing":
                has_missing = True

            errors.append(
                {
                    "field": field_name,
                    "message": str(item.get("msg", "Invalid value")),
                    "type": err_type,
                }
            )

        error_code = (
            ErrorCode.MISSING_MANDATORY_FIELD.value
            if has_missing
            else ErrorCode.INVALID_FIELD_VALUE.value
        )
        content = {
            "error_code": error_code,
            "message": "Payload validation failed.",
            "field_errors": errors,
            "request_id": str(uuid4()),
        }
        return JSONResponse(status_code=400, content=content)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict):
            content = exc.detail
        else:
            content = {
                "error_code": "HTTP_ERROR",
                "message": str(exc.detail),
                "request_id": str(uuid4()),
            }
        return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)

    app.include_router(api_router)

    if settings.observability_metrics_enabled:
        app.mount("/metrics", make_asgi_app())

    return app
