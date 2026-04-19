from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from redis import Redis

from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.settings import get_settings

_MEMORY_BATCH_JOBS: dict[str, dict[str, Any]] = {}


def dispatch_batch_job(*, batch_id: str, items: list[dict[str, Any]], stress_scenario: str) -> None:
    from fincorp_engine.workers.tasks import process_batch_job

    process_batch_job.delay(batch_id=batch_id, items=items, stress_scenario=stress_scenario)


class BatchJobService:
    def __init__(self) -> None:
        self._settings = get_settings()

    async def create_and_enqueue(
        self,
        *,
        items: list[dict[str, Any]],
        stress_scenario: str,
    ) -> dict:
        batch_id = str(uuid4())
        now = datetime.now(UTC).isoformat()
        requested_count = len(items)

        job = {
            "batch_id": batch_id,
            "status": "ACCEPTED",
            "state": "QUEUED",
            "requested_count": requested_count,
            "processed_count": 0,
            "success_count": 0,
            "failed_count": 0,
            "progress_pct": 0,
            "stress_scenario": stress_scenario,
            "submitted_at": now,
            "updated_at": now,
            "status_url": f"/v2/collateral/valuate/batch/{batch_id}",
            "results": [],
        }

        _MEMORY_BATCH_JOBS[batch_id] = dict(job)
        await self._persist_status_async(batch_id=batch_id, job=job)

        dispatch_batch_job(batch_id=batch_id, items=items, stress_scenario=stress_scenario)
        return job

    async def get_status(self, *, batch_id: str) -> dict[str, Any] | None:
        redis_value = await self._load_status_async(batch_id=batch_id)
        if redis_value is not None:
            return redis_value
        return _MEMORY_BATCH_JOBS.get(batch_id)

    async def _persist_status_async(self, *, batch_id: str, job: dict[str, Any]) -> None:
        try:
            client = await redis_client._get_client()  # noqa: SLF001
            await client.set(
                name=self._status_key(batch_id),
                value=self._serialize(job),
                ex=self._settings.batch_job_status_ttl_seconds,
            )
        except Exception:
            pass

    async def _load_status_async(self, *, batch_id: str) -> dict[str, Any] | None:
        try:
            client = await redis_client._get_client()  # noqa: SLF001
            payload = await client.get(name=self._status_key(batch_id))
            if payload is None:
                return None
            return self._deserialize(str(payload))
        except Exception:
            return None

    @staticmethod
    def _serialize(job: dict[str, Any]) -> str:
        import json

        return json.dumps(job, separators=(",", ":"), sort_keys=False)

    @staticmethod
    def _deserialize(payload: str) -> dict[str, Any]:
        import json

        return dict(json.loads(payload))

    @staticmethod
    def _status_key(batch_id: str) -> str:
        return f"batch_job_status:{batch_id}"


class BatchJobStateStore:
    def __init__(self) -> None:
        self._settings = get_settings()

    def load(self, *, redis_client_sync: Redis, batch_id: str) -> dict[str, Any] | None:
        payload = redis_client_sync.get(name=self._status_key(batch_id))
        if payload is None:
            return _MEMORY_BATCH_JOBS.get(batch_id)
        return self._deserialize(str(payload))

    def save(self, *, redis_client_sync: Redis, batch_id: str, job: dict[str, Any]) -> None:
        _MEMORY_BATCH_JOBS[batch_id] = dict(job)
        redis_client_sync.set(
            name=self._status_key(batch_id),
            value=self._serialize(job),
            ex=self._settings.batch_job_status_ttl_seconds,
        )

    @staticmethod
    def _serialize(job: dict[str, Any]) -> str:
        import json

        return json.dumps(job, separators=(",", ":"), sort_keys=False)

    @staticmethod
    def _deserialize(payload: str) -> dict[str, Any]:
        import json

        return dict(json.loads(payload))

    @staticmethod
    def _status_key(batch_id: str) -> str:
        return f"batch_job_status:{batch_id}"
