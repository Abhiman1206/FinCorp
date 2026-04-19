from fincorp_engine.workers.tasks import process_batch_job


class _FakeRedis:
    def __init__(self):
        self._store = {}

    def get(self, name):
        return self._store.get(name)

    def set(self, name, value, ex=None):  # noqa: ARG002
        self._store[name] = value
        return True

    def close(self):
        return None


def test_batch_worker_updates_progress_and_completes(monkeypatch) -> None:
    fake_redis = _FakeRedis()

    monkeypatch.setattr(
        "fincorp_engine.workers.tasks.Redis.from_url",
        lambda *args, **kwargs: fake_redis,
    )

    async def _fake_execute_single(*, payload, request_id, session_factory):  # noqa: ARG001
        return ({"request_id": request_id, "status": "SUCCESS"}, 200)

    monkeypatch.setattr("fincorp_engine.workers.tasks._execute_single", _fake_execute_single)

    task_result = process_batch_job.run(
        batch_id="batch-test-1",
        items=[
            {
                "coordinates": {"lat": 18.5204, "lng": 73.8567},
                "property_type": "RESIDENTIAL",
                "property_subtype": "APARTMENT",
                "carpet_area_sqft": 901,
                "age_years": 10,
            },
            {
                "coordinates": {"lat": 18.6204, "lng": 73.9567},
                "property_type": "RESIDENTIAL",
                "property_subtype": "APARTMENT",
                "carpet_area_sqft": 902,
                "age_years": 11,
            },
        ],
        stress_scenario="BASELINE",
    )

    assert task_result["state"] == "COMPLETED"
    assert task_result["status"] == "SUCCESS"
    assert task_result["processed_count"] == 2
    assert task_result["success_count"] == 2
    assert task_result["failed_count"] == 0
    assert task_result["progress_pct"] == 100
    assert len(task_result["results"]) == 2
