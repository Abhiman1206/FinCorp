from fastapi.testclient import TestClient

from fincorp_engine.main import app

client = TestClient(app)
AUTH_TOKEN = "test-api-key"
AUTH_HEADERS = {"Authorization": f"Bearer {AUTH_TOKEN}"}


def _sample_item(*, idx: int = 1) -> dict:
    return {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 900 + idx,
        "age_years": 10,
        "caller_reference_id": f"batch-{idx}",
    }


def test_v2_batch_enqueue_returns_accepted_contract(monkeypatch) -> None:
    monkeypatch.setattr(
        "fincorp_engine.modules.batch.service.dispatch_batch_job",
        lambda **kwargs: None,
    )

    payload = {
        "items": [_sample_item(idx=1), _sample_item(idx=2)],
        "stress_scenario": "BASELINE",
    }

    response = client.post(
        "/v2/collateral/valuate/batch",
        json=payload,
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "ACCEPTED"
    assert "batch_id" in data
    assert data["requested_count"] == 2
    assert data["processed_count"] == 0
    assert data["progress_pct"] == 0
    assert data["state"] == "QUEUED"
    assert data["status_url"].endswith(data["batch_id"])


def test_v2_batch_rejects_more_than_500_items() -> None:
    payload = {
        "items": [_sample_item(idx=i) for i in range(1, 503)],
        "stress_scenario": "BASELINE",
    }

    response = client.post(
        "/v2/collateral/valuate/batch",
        json=payload,
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "INVALID_FIELD_VALUE"


def test_v2_batch_status_lookup_returns_stubbed_state(monkeypatch) -> None:
    monkeypatch.setattr(
        "fincorp_engine.modules.batch.service.dispatch_batch_job",
        lambda **kwargs: None,
    )

    create_response = client.post(
        "/v2/collateral/valuate/batch",
        json={"items": [_sample_item(idx=1)]},
        headers=AUTH_HEADERS,
    )
    batch_id = create_response.json()["batch_id"]

    status_response = client.get(
        f"/v2/collateral/valuate/batch/{batch_id}",
        headers=AUTH_HEADERS,
    )

    assert status_response.status_code == 200
    data = status_response.json()
    assert data["batch_id"] == batch_id
    assert data["state"] == "QUEUED"
    assert data["processed_count"] == 0


def test_v2_batch_returns_dependency_outage_when_dispatch_fails(monkeypatch) -> None:
    def _raise_dispatch(**kwargs):
        raise RuntimeError("broker unavailable")

    monkeypatch.setattr(
        "fincorp_engine.modules.batch.service.dispatch_batch_job",
        _raise_dispatch,
    )

    response = client.post(
        "/v2/collateral/valuate/batch",
        json={"items": [_sample_item(idx=1)]},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 503
    data = response.json()
    assert data["error_code"] == "DEPENDENCY_OUTAGE"
