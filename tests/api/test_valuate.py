from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.main import app
from fincorp_engine.orchestrator.orchestrator import ValuationOrchestrator
from fincorp_engine.settings import get_settings

client = TestClient(app)
AUTH_TOKEN = "test-api-key"
AUTH_HEADERS = {"Authorization": f"Bearer {AUTH_TOKEN}"}


def _post_valuate(payload: dict):
    return client.post("/v1/collateral/valuate", json=payload, headers=AUTH_HEADERS)


def _get_valuation(request_id: str, headers: dict[str, str] | None = None):
    request_headers = headers if headers is not None else AUTH_HEADERS
    return client.get(f"/v1/collateral/valuate/{request_id}", headers=request_headers)


def _analysis_result_stub() -> dict:
    return {
        "feature_vector": {
            "request_id": "stub-request",
            "features": {
                "circle_rate_psf": 12000.0,
                "ipi_score": 70.0,
                "neighbourhood_quality_score": 68.0,
                "carpet_area_sqft": 950.0,
                "age_bracket_encoded": 1,
                "floor_ratio": 0.5,
                "configuration_fungibility_score": 1.0,
                "listing_density_score": 0.55,
                "absorption_proxy": 0.55,
                "price_to_asking_ratio": 0.97,
                "property_type_encoded": 0,
                "city_tier_encoded": 1,
            },
            "checks": {
                "fraud_flags": [],
                "sparse_data": False,
            },
        },
        "analysis_artifacts": {
            "feature_lineage": [],
            "fraud_check_results": [],
            "data_coverage": {
                "sparse_data": False,
                "missing_poi_types": [],
                "sparse_listing_data": False,
                "selected_zone_id": "stub-zone",
            },
        },
    }


def test_valuate_with_coordinates_returns_contract_shape(monkeypatch) -> None:
    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 200
    data = response.json()
    assert "request_id" in data
    assert data["status"] == "SUCCESS"
    assert "market_value_range" in data
    assert "distress_value_range" in data
    assert "resale_potential_index" in data
    assert "rpi_classification" in data
    assert "estimated_time_to_liquidate_days" in data
    assert "confidence_score" in data
    assert "requires_manual_review" in data
    assert "key_value_drivers" in data
    assert "risk_flags" in data
    assert "collateral_summary" in data
    assert "model_metadata" in data
    assert "stage_timings" in data
    assert "total_elapsed_ms" in data
    assert isinstance(data["stage_timings"], dict)
    assert isinstance(data["total_elapsed_ms"], int)


def test_valuate_with_commercial_property_returns_contract_shape(monkeypatch) -> None:
    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "COMMERCIAL",
        "property_subtype": "SHOP",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert "market_value_range" in data
    assert "distress_value_range" in data
    assert "resale_potential_index" in data
    assert "estimated_time_to_liquidate_days" in data


def test_valuate_with_short_leasehold_emits_leasehold_risk_flag(monkeypatch) -> None:
    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
        "tenure_type": "LEASEHOLD",
        "lease_years_remaining": 20,
    }

    response = _post_valuate(payload)

    assert response.status_code == 200
    data = response.json()
    returned_codes = {flag["flag_code"] for flag in data["risk_flags"]}
    assert "LEASEHOLD_SHORT_TENURE" in returned_codes


def test_valuate_without_address_or_coordinates_returns_bad_request() -> None:
    payload = {
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "MISSING_MANDATORY_FIELD"


def test_valuate_with_unsupported_property_type_returns_422() -> None:
    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "INDUSTRIAL",
        "property_subtype": "WAREHOUSE",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 422
    data = response.json()
    assert data["error_code"] == "UNSUPPORTED_PROPERTY_TYPE"


def test_valuate_with_address_geocoding_failure_returns_bad_request(monkeypatch) -> None:
    async def fake_geocode_address(_: str) -> dict[str, float | str] | None:
        return None

    monkeypatch.setattr(
        "fincorp_engine.clients.geocoding.geocoding_client.geocode_address",
        fake_geocode_address,
    )

    payload = {
        "address": "Unknown Place 123",
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "GEOCODING_FAILED"
    assert "request_id" in data


def test_valuate_with_out_of_coverage_coordinates_returns_422() -> None:
    payload = {
        "coordinates": {"lat": -33.8688, "lng": 151.2093},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 422
    data = response.json()
    assert data["error_code"] == "LOCATION_OUTSIDE_COVERAGE"
    assert "request_id" in data


def test_valuate_when_reporting_stage_fails_returns_model_inference_error(monkeypatch) -> None:
    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )

    def _raise_reporting_failure(*args, **kwargs):
        raise RuntimeError("shap explainability failed")

    monkeypatch.setattr(
        "fincorp_engine.modules.reporting.service.ReportingService.build_shap_driver_payload",
        _raise_reporting_failure,
    )

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 500
    data = response.json()
    assert data["error_code"] == "MODEL_INFERENCE_ERROR"
    assert "request_id" in data


def test_valuate_missing_required_field_returns_field_level_error() -> None:
    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "MISSING_MANDATORY_FIELD"
    assert data["field_errors"][0]["field"] == "property_type"


def test_valuate_invalid_field_value_returns_field_level_error() -> None:
    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": -1,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "INVALID_FIELD_VALUE"
    assert data["field_errors"][0]["field"] == "carpet_area_sqft"


def test_valuate_timeout_returns_stage_timeout(monkeypatch) -> None:
    async def _slow_ingest(self, *, payload, request_id):  # noqa: ARG001
        import asyncio

        await asyncio.sleep(1.1)
        return {}

    monkeypatch.setattr(ValuationOrchestrator, "_ingest", _slow_ingest)

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 504
    data = response.json()
    assert data["error_code"] == "STAGE_TIMEOUT"
    assert data["failed_at_stage"] == "ingestion"
    assert "stage_timings" in data
    assert "total_elapsed_ms" in data


def test_valuate_retries_geocoding_transient_error(monkeypatch) -> None:
    calls = {"count": 0}

    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )

    async def _flaky_geocode(_: str):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("temporary geocoding outage")
        return {"lat": 18.5204, "lng": 73.8567, "city": "Pune", "state": "Maharashtra"}

    monkeypatch.setattr(
        "fincorp_engine.clients.geocoding.geocoding_client.geocode_address",
        _flaky_geocode,
    )

    payload = {
        "address": "Koregaon Park, Pune",
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 200
    assert calls["count"] >= 2


def test_valuate_requires_bearer_auth() -> None:
    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = client.post("/v1/collateral/valuate", json=payload)

    assert response.status_code == 401
    data = response.json()
    assert data["error_code"] == "UNAUTHORIZED"
    assert "request_id" in data


def test_valuate_rate_limit_per_key() -> None:
    settings = get_settings()
    original_increment = redis_client.increment_with_expiry
    original_ttl = redis_client.ttl
    original_keys = settings.security_api_keys
    original_enabled = settings.security_rate_limit_enabled
    original_limit = settings.security_rate_limit_requests
    original_window = settings.security_rate_limit_window_seconds
    try:
        state = {"count": 0}

        async def _fake_increment_with_expiry(key: str, ttl_seconds: int) -> int:  # noqa: ARG001
            state["count"] += 1
            return state["count"]

        async def _fake_ttl(key: str) -> int:  # noqa: ARG001
            return 60

        settings.security_api_keys = "test-api-key,rate-limit-test-key"
        settings.security_rate_limit_enabled = True
        settings.security_rate_limit_requests = 1
        settings.security_rate_limit_window_seconds = 60
        redis_client.increment_with_expiry = _fake_increment_with_expiry
        redis_client.ttl = _fake_ttl

        payload = {
            "coordinates": {"lat": 18.5204, "lng": 73.8567},
            "property_type": "RESIDENTIAL",
            "property_subtype": "APARTMENT",
            "carpet_area_sqft": 950,
            "age_years": 11,
        }

        headers = {"Authorization": "Bearer rate-limit-test-key"}
        first = client.post("/v1/collateral/valuate", json=payload, headers=headers)
        second = client.post("/v1/collateral/valuate", json=payload, headers=headers)

        assert first.status_code in {200, 400, 422, 500, 503, 504}
        assert second.status_code == 429
        body = second.json()
        assert body["error_code"] == "RATE_LIMIT_EXCEEDED"
    finally:
        redis_client.increment_with_expiry = original_increment
        redis_client.ttl = original_ttl
        settings.security_api_keys = original_keys
        settings.security_rate_limit_enabled = original_enabled
        settings.security_rate_limit_requests = original_limit
        settings.security_rate_limit_window_seconds = original_window


def test_valuate_dependency_outage_maps_to_service_unavailable(monkeypatch) -> None:
    async def _failing_geocode(_: str):
        raise RuntimeError("dependency unavailable")

    monkeypatch.setattr(
        "fincorp_engine.clients.geocoding.geocoding_client.geocode_address",
        _failing_geocode,
    )

    payload = {
        "address": "Koregaon Park, Pune",
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
    }

    response = _post_valuate(payload)

    assert response.status_code == 503
    body = response.json()
    assert body["error_code"] == "DEPENDENCY_OUTAGE"
    assert "request_id" in body


def test_acceptance_mandatory_only_payload_resilience_threshold(monkeypatch) -> None:
    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )

    successful_or_degraded = 0
    attempts = 20

    for index in range(attempts):
        payload = {
            "coordinates": {
                "lat": 18.5204 + (index * 0.0001),
                "lng": 73.8567 + (index * 0.0001),
            },
            "property_type": "RESIDENTIAL",
            "property_subtype": "APARTMENT",
            "carpet_area_sqft": 900 + index,
            "age_years": 5 + (index % 10),
        }

        response = _post_valuate(payload)
        if response.status_code == 200:
            body = response.json()
            if body.get("status") == "SUCCESS" and "request_id" in body:
                successful_or_degraded += 1

    resilience_ratio = successful_or_degraded / attempts
    assert resilience_ratio >= 0.90


def test_retrieve_valuation_requires_bearer_auth() -> None:
    response = client.get(f"/v1/collateral/valuate/{uuid4()}")

    assert response.status_code == 401
    body = response.json()
    assert body["error_code"] == "UNAUTHORIZED"


def test_retrieve_valuation_not_found(monkeypatch) -> None:
    async def _not_found(*, session, request_id):  # noqa: ARG001
        return None

    monkeypatch.setattr(
        "fincorp_engine.api.v1.endpoints.valuate._find_audit_record",
        _not_found,
    )

    response = _get_valuation(str(uuid4()))

    assert response.status_code == 404
    body = response.json()
    assert body["error_code"] == "NOT_FOUND"


def test_retrieve_valuation_expired(monkeypatch) -> None:
    expired_record = SimpleNamespace(
        created_at=datetime.now(UTC) - timedelta(days=200),
        response_payload={"request_id": "old-request", "status": "SUCCESS"},
    )

    async def _expired(*, session, request_id):  # noqa: ARG001
        return expired_record

    monkeypatch.setattr(
        "fincorp_engine.api.v1.endpoints.valuate._find_audit_record",
        _expired,
    )

    response = _get_valuation(str(uuid4()))

    assert response.status_code == 404
    body = response.json()
    assert body["error_code"] == "NOT_FOUND"


def test_retrieve_valuation_success(monkeypatch) -> None:
    expected = {
        "request_id": str(uuid4()),
        "status": "SUCCESS",
        "model_metadata": {
            "avm_model_version": "1.0.0",
            "rpi_model_version": "1.0.0",
            "data_snapshot_date": "2026-04-17",
            "circle_rate_reference": "DLC Reference",
        },
    }
    record = SimpleNamespace(
        created_at=datetime.now(UTC) - timedelta(days=1),
        response_payload=expected,
    )

    async def _found(*, session, request_id):  # noqa: ARG001
        return record

    monkeypatch.setattr(
        "fincorp_engine.api.v1.endpoints.valuate._find_audit_record",
        _found,
    )

    response = _get_valuation(expected["request_id"])

    assert response.status_code == 200
    assert response.json() == expected


def test_valuate_with_images_returns_success_and_preserves_contract(monkeypatch) -> None:
    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    async def _fake_analyze_images(images):  # noqa: ARG001
        return {
            "source": "image",
            "condition_score": 78.0,
            "confidence": 0.84,
            "degraded": False,
            "notes": [],
        }

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )
    monkeypatch.setattr(
        "fincorp_engine.clients.vision.vision_client.analyze_property_images",
        _fake_analyze_images,
    )

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
        "images": [
            {
                "url": "https://example.com/front-view.jpg",
                "source_trust": "HIGH",
            }
        ],
    }

    response = _post_valuate(payload)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "SUCCESS"
    assert "market_value_range" in body
    assert "distress_value_range" in body
    assert "risk_flags" in body


def test_valuate_with_too_many_images_returns_field_validation_error() -> None:
    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
        "images": [
            {
                "url": f"https://example.com/img-{idx}.jpg",
                "source_trust": "MEDIUM",
            }
            for idx in range(11)
        ],
    }

    response = _post_valuate(payload)

    assert response.status_code == 400
    body = response.json()
    assert body["error_code"] == "INVALID_FIELD_VALUE"
    assert any(err["field"] == "images" for err in body["field_errors"])


def test_valuate_image_dependency_outage_degrades_gracefully(monkeypatch) -> None:
    async def _fake_build_features(*args, **kwargs):
        return _analysis_result_stub()

    async def _failing_image_analysis(images):  # noqa: ARG001
        raise RuntimeError("vision provider outage")

    monkeypatch.setattr(
        "fincorp_engine.modules.analysis.service.AnalysisService.build_features",
        _fake_build_features,
    )
    monkeypatch.setattr(
        "fincorp_engine.clients.vision.vision_client.analyze_property_images",
        _failing_image_analysis,
    )

    payload = {
        "coordinates": {"lat": 18.5204, "lng": 73.8567},
        "property_type": "RESIDENTIAL",
        "property_subtype": "APARTMENT",
        "carpet_area_sqft": 950,
        "age_years": 11,
        "images": [
            {
                "url": "https://example.com/interior.jpg",
                "source_trust": "LOW",
            }
        ],
    }

    response = _post_valuate(payload)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "SUCCESS"
    assert any(
        flag["flag_code"] == "IMAGE_CONDITION_LOW_CONFIDENCE" for flag in body["risk_flags"]
    )