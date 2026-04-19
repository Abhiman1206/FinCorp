import asyncio
import os
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from fincorp_engine.db.engine import get_engine, get_session_factory
from fincorp_engine.main import app
from fincorp_engine.models.audit_record import AuditRecord
from fincorp_engine.models.base import Base
from fincorp_engine.settings import get_settings

RUN_INTEGRATION = os.getenv("FINCORP_RUN_INTEGRATION", "0") == "1"
AUTH_HEADERS = {"Authorization": "Bearer test-api-key"}


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()


def test_audit_record_persisted_when_enabled() -> None:
    if not RUN_INTEGRATION:
        return

    get_settings.cache_clear()

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    with TestClient(app) as client:
        response = client.post("/v1/collateral/valuate", json=payload, headers=AUTH_HEADERS)

    assert response.status_code == 200
    request_id = UUID(response.json()["request_id"])

    async def _query() -> AuditRecord | None:
        engine = get_engine()
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        session_factory = get_session_factory()
        async with session_factory() as session:
            result = await session.execute(
                select(AuditRecord).where(AuditRecord.request_id == request_id)
            )
            return result.scalar_one_or_none()

    record = _run(_query())

    assert record is not None
    assert record.status == "SUCCESS"
    assert record.request_payload["coordinates"]["lat"] == "***"
    assert record.request_payload["coordinates"]["lng"] == "***"
