from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fincorp_engine.api.schemas.requests import ValuateRequest
from fincorp_engine.api.security import enforce_rate_limit
from fincorp_engine.db.engine import get_db_session
from fincorp_engine.models.audit_record import AuditRecord
from fincorp_engine.observability.logging import mask_pii
from fincorp_engine.orchestrator import ValuationOrchestrator
from fincorp_engine.settings import get_settings

router = APIRouter(prefix="/v1/collateral", tags=["collateral"])


@router.post("/valuate")
async def valuate(
    payload: ValuateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    _: None = Depends(enforce_rate_limit),
) -> JSONResponse:
    request_uuid = uuid4()
    request_id = str(request_uuid)
    request_payload = payload.model_dump(mode="json", exclude_none=True)

    orchestrator = ValuationOrchestrator(session=session)
    outcome = await orchestrator.execute(payload, request_id=request_id)

    return await _respond_with_audit(
        session=session,
        request_uuid=request_uuid,
        caller_reference_id=payload.caller_reference_id,
        request_payload=request_payload,
        response_payload=outcome.payload,
        status=outcome.status,
        status_code=outcome.status_code,
        content=outcome.payload,
    )


@router.get("/valuate/{request_id}")
async def retrieve_valuation(
    request_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    _: None = Depends(enforce_rate_limit),
) -> JSONResponse:
    record = await _find_audit_record(session=session, request_id=request_id)
    if record is None:
        return _not_found_payload(request_id)

    if _is_expired(record.created_at):
        return _not_found_payload(request_id)

    if record.response_payload is None:
        return _not_found_payload(request_id)

    return JSONResponse(status_code=200, content=record.response_payload)


async def _respond_with_audit(
    *,
    session: AsyncSession,
    request_uuid: UUID,
    caller_reference_id: str | None,
    request_payload: dict,
    response_payload: dict,
    status: str,
    status_code: int,
    content: dict,
) -> JSONResponse:
    await _persist_audit_record(
        session=session,
        request_uuid=request_uuid,
        caller_reference_id=caller_reference_id,
        request_payload=request_payload,
        response_payload=response_payload,
        status=status,
    )
    return JSONResponse(status_code=status_code, content=content)


async def _persist_audit_record(
    *,
    session: AsyncSession,
    request_uuid: UUID,
    caller_reference_id: str | None,
    request_payload: dict,
    response_payload: dict,
    status: str,
) -> None:
    if not get_settings().audit_persistence_enabled:
        return

    record = AuditRecord(
        request_id=request_uuid,
        caller_reference_id=caller_reference_id,
        request_payload=mask_pii(request_payload),
        response_payload=mask_pii(response_payload),
        status=status,
    )
    session.add(record)
    try:
        await session.commit()
    except Exception:
        await session.rollback()


async def _find_audit_record(*, session: AsyncSession, request_id: UUID) -> AuditRecord | None:
    statement = select(AuditRecord).where(AuditRecord.request_id == request_id)
    result = await session.execute(statement)
    return result.scalar_one_or_none()


def _is_expired(created_at: datetime) -> bool:
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)

    retention_days = get_settings().security_retrieval_retention_days
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    return created_at < cutoff


def _not_found_payload(request_id: UUID) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "error_code": "NOT_FOUND",
            "message": "No retained valuation found for the provided request_id.",
            "request_id": str(uuid4()),
            "lookup_request_id": str(request_id),
        },
    )
