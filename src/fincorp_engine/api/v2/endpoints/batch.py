from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from fincorp_engine.api.schemas.requests import BatchValuateRequest
from fincorp_engine.api.security import enforce_rate_limit
from fincorp_engine.modules.batch.service import BatchJobService

router = APIRouter(prefix="/v2/collateral", tags=["collateral-v2"])


@router.post("/valuate/batch")
async def enqueue_batch_valuation(
    payload: BatchValuateRequest,
    _: None = Depends(enforce_rate_limit),
) -> JSONResponse:
    service = BatchJobService()
    stress_scenario = (
        payload.stress_scenario.value
        if payload.stress_scenario is not None
        else "BASELINE"
    )
    try:
        job = await service.create_and_enqueue(
            items=[item.model_dump(mode="json", exclude_none=True) for item in payload.items],
            stress_scenario=stress_scenario,
        )
    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "error_code": "DEPENDENCY_OUTAGE",
                "message": "Batch queueing is temporarily unavailable.",
                "request_id": str(uuid4()),
            },
        )
    return JSONResponse(status_code=202, content=job)


@router.get("/valuate/batch/{batch_id}")
async def get_batch_valuation_status(
    batch_id: str,
    _: Annotated[None, Depends(enforce_rate_limit)],
) -> JSONResponse:
    service = BatchJobService()
    job = await service.get_status(batch_id=batch_id)
    if job is None:
        return JSONResponse(
            status_code=404,
            content={
                "error_code": "NOT_FOUND",
                "message": "No batch valuation job found for the provided batch_id.",
                "request_id": str(uuid4()),
                "batch_id": batch_id,
            },
        )
    return JSONResponse(status_code=200, content=job)
