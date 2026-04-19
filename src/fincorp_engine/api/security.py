from __future__ import annotations

import hashlib
import secrets
from time import time
from uuid import uuid4

from fastapi import Depends, Header, HTTPException, Request

from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.settings import get_settings


def _request_error_payload(*, code: str, message: str) -> dict[str, str]:
    return {
        "error_code": code,
        "message": message,
        "request_id": str(uuid4()),
    }


def _configured_api_keys() -> list[str]:
    raw = get_settings().security_api_keys
    return [value.strip() for value in raw.split(",") if value.strip()]


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None

    try:
        scheme, token = authorization.split(" ", 1)
    except ValueError:
        return None

    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _api_key_id(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]


async def require_api_key(
    request: Request,
    authorization: str | None = Header(default=None),
) -> str:
    settings = get_settings()
    if not settings.security_auth_enabled:
        request.state.api_key_id = "anonymous"
        return "anonymous"

    configured_api_keys = _configured_api_keys()
    if not configured_api_keys:
        raise HTTPException(
            status_code=503,
            detail=_request_error_payload(
                code="SERVICE_UNAVAILABLE",
                message="API key configuration is missing.",
            ),
        )

    token = _extract_bearer_token(authorization)
    if token is None:
        raise HTTPException(
            status_code=401,
            detail=_request_error_payload(
                code="UNAUTHORIZED",
                message="Missing or invalid Authorization header.",
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )

    for candidate in configured_api_keys:
        if secrets.compare_digest(token, candidate):
            key_id = _api_key_id(candidate)
            request.state.api_key_id = key_id
            return key_id

    raise HTTPException(
        status_code=401,
        detail=_request_error_payload(
            code="UNAUTHORIZED",
            message="Invalid API key.",
        ),
        headers={"WWW-Authenticate": "Bearer"},
    )


async def enforce_rate_limit(
    _: Request,
    api_key_id: str = Depends(require_api_key),
) -> None:
    settings = get_settings()
    if not settings.security_rate_limit_enabled:
        return

    window = settings.security_rate_limit_window_seconds
    limit = settings.security_rate_limit_requests
    bucket = int(time() // window)

    counter_key = f"ratelimit:{api_key_id}:{bucket}"
    observed = await redis_client.increment_with_expiry(counter_key, ttl_seconds=window)
    if observed <= limit:
        return

    ttl = await redis_client.ttl(counter_key)
    retry_after = max(ttl, 1)
    raise HTTPException(
        status_code=429,
        detail=_request_error_payload(
            code="RATE_LIMIT_EXCEEDED",
            message="Rate limit exceeded for API key.",
        ),
        headers={"Retry-After": str(retry_after)},
    )
