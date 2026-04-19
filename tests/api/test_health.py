from fastapi.testclient import TestClient

from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.db import engine as db_engine
from fincorp_engine.main import app

client = TestClient(app)


def test_liveness_returns_ok() -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_returns_ready() -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_db_readiness_returns_ready(monkeypatch) -> None:
    async def fake_check_database_connection() -> bool:
        return True

    monkeypatch.setattr(db_engine, "check_database_connection", fake_check_database_connection)

    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "service": "database"}


def test_db_readiness_returns_not_ready(monkeypatch) -> None:
    async def fake_check_database_connection() -> bool:
        return False

    monkeypatch.setattr(db_engine, "check_database_connection", fake_check_database_connection)

    response = client.get("/health/db")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "service": "database"}


def test_cache_readiness_returns_ready(monkeypatch) -> None:
    async def fake_ping() -> bool:
        return True

    monkeypatch.setattr(redis_client, "ping", fake_ping)

    response = client.get("/health/cache")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "service": "cache"}


def test_cache_readiness_returns_not_ready(monkeypatch) -> None:
    async def fake_ping() -> bool:
        return False

    monkeypatch.setattr(redis_client, "ping", fake_ping)

    response = client.get("/health/cache")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "service": "cache"}
