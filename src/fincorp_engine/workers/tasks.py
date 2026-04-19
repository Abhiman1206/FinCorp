from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from redis import Redis

from fincorp_engine.api.schemas.requests import ValuateRequest
from fincorp_engine.db.engine import init_engine
from fincorp_engine.db.session import get_session_factory
from fincorp_engine.modules.batch.service import BatchJobStateStore
from fincorp_engine.orchestrator.orchestrator import ValuationOrchestrator
from fincorp_engine.settings import get_settings
from fincorp_engine.workers.celery_app import celery_app


@celery_app.task(name="fincorp_engine.batch.process_batch_job", bind=True)
def process_batch_job(
    self,
    *,
    batch_id: str,
    items: list[dict],
    stress_scenario: str,
) -> dict:
    del self  # Celery task context is currently unused.

    settings = get_settings()
    redis_sync = Redis.from_url(settings.redis_url, decode_responses=True)
    store = BatchJobStateStore()

    existing = store.load(redis_client_sync=redis_sync, batch_id=batch_id)
    if existing is None:
        existing = {
            "batch_id": batch_id,
            "status": "ACCEPTED",
            "state": "QUEUED",
            "requested_count": len(items),
            "processed_count": 0,
            "success_count": 0,
            "failed_count": 0,
            "progress_pct": 0,
            "stress_scenario": stress_scenario,
            "submitted_at": datetime.now(UTC).isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
            "status_url": f"/v2/collateral/valuate/batch/{batch_id}",
            "results": [],
        }

    existing["state"] = "RUNNING"
    existing["status"] = "IN_PROGRESS"
    existing["updated_at"] = datetime.now(UTC).isoformat()
    store.save(redis_client_sync=redis_sync, batch_id=batch_id, job=existing)

    init_engine()
    session_factory = get_session_factory()

    total = max(len(items), 1)
    processed = 0
    success_count = 0
    failed_count = 0
    results: list[dict] = []

    for item in items:
        processed += 1
        caller_reference_id = item.get("caller_reference_id")
        request_id = str(uuid4())
        try:
            payload = ValuateRequest.model_validate(item)
            outcome_payload, status_code = asyncio.run(
                _execute_single(
                    payload=payload,
                    request_id=request_id,
                    session_factory=session_factory,
                )
            )
            if status_code == 200:
                success_count += 1
            else:
                failed_count += 1

            results.append(
                {
                    "request_id": request_id,
                    "caller_reference_id": caller_reference_id,
                    "status_code": status_code,
                    "response": outcome_payload,
                }
            )
        except Exception as exc:
            failed_count += 1
            results.append(
                {
                    "request_id": request_id,
                    "caller_reference_id": caller_reference_id,
                    "status_code": 500,
                    "response": {
                        "error_code": "BATCH_ITEM_PROCESSING_FAILED",
                        "message": str(exc),
                        "request_id": request_id,
                    },
                }
            )

        progress_pct = int((processed / total) * 100)
        job = store.load(redis_client_sync=redis_sync, batch_id=batch_id) or existing
        job["state"] = "RUNNING"
        job["status"] = "IN_PROGRESS"
        job["processed_count"] = processed
        job["success_count"] = success_count
        job["failed_count"] = failed_count
        job["progress_pct"] = progress_pct
        job["results"] = results
        job["updated_at"] = datetime.now(UTC).isoformat()
        store.save(redis_client_sync=redis_sync, batch_id=batch_id, job=job)

    final_job = store.load(redis_client_sync=redis_sync, batch_id=batch_id) or existing
    final_job["state"] = "COMPLETED"
    final_job["status"] = "SUCCESS" if failed_count == 0 else "PARTIAL_SUCCESS"
    final_job["processed_count"] = processed
    final_job["success_count"] = success_count
    final_job["failed_count"] = failed_count
    final_job["progress_pct"] = 100
    final_job["results"] = results
    final_job["updated_at"] = datetime.now(UTC).isoformat()
    final_job["completed_at"] = datetime.now(UTC).isoformat()
    store.save(redis_client_sync=redis_sync, batch_id=batch_id, job=final_job)
    redis_sync.close()
    return final_job


async def _execute_single(*, payload, request_id: str, session_factory):
    async with session_factory() as session:
        orchestrator = ValuationOrchestrator(session=session)
        outcome = await orchestrator.execute(payload, request_id=request_id)
        return outcome.payload, outcome.status_code
