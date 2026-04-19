import asyncio

from fincorp_engine.api.schemas.requests import ValuateRequest
from fincorp_engine.orchestrator.error_registry import ErrorCode
from fincorp_engine.orchestrator.orchestrator import ValuationOrchestrator
from fincorp_engine.orchestrator.policies import CircuitBreaker


def _payload() -> ValuateRequest:
    return ValuateRequest(
        coordinates={"lat": 18.5204, "lng": 73.8567},
        property_type="RESIDENTIAL",
        property_subtype="APARTMENT",
        carpet_area_sqft=950,
        age_years=11,
    )


async def _test_orchestrator_success_path_populates_timing_metadata() -> None:
    orchestrator = ValuationOrchestrator(session=None)  # type: ignore[arg-type]

    async def _ingest(*, payload, request_id):  # noqa: ARG001
        return {
            "request_id": request_id,
            "location": {"city": "Pune"},
            "property": {
                "subtype": "APARTMENT",
                "age_years": 11,
                "optional": {"legal_status_indicator": None},
            },
        }

    async def _analyze(*, normalized_request):  # noqa: ARG001
        return {"feature_vector": {"features": {}, "checks": {}}}

    async def _predict(*, normalized_request, analysis_result):  # noqa: ARG001
        return {
            "prediction_service": object(),
            "prediction_result": {
                "market_value_range": {},
                "distress_value_range": {},
                "resale_potential_index": 50,
                "rpi_classification": "MODERATE_LIQUIDITY",
                "estimated_time_to_liquidate_days": {"lower_bound": 10, "upper_bound": 20},
                "confidence_score": 0.8,
                "requires_manual_review": False,
                "risk_signals": [],
                "model_metadata": {},
            },
        }

    async def _report(
        *, request_id, normalized_request, analysis_result, prediction_result  # noqa: ARG001
    ):
        return {"request_id": request_id, "status": "SUCCESS"}

    orchestrator._ingest = _ingest  # type: ignore[method-assign]
    orchestrator._analyze = _analyze  # type: ignore[method-assign]
    orchestrator._predict = _predict  # type: ignore[method-assign]
    orchestrator._report = _report  # type: ignore[method-assign]

    outcome = await orchestrator.execute(_payload(), request_id="req-1")

    assert outcome.status_code == 200
    assert outcome.payload["request_id"] == "req-1"
    assert "stage_timings" in outcome.payload
    assert "total_elapsed_ms" in outcome.payload
    assert set(outcome.payload["stage_timings"].keys()) == {
        "ingestion",
        "analysis",
        "prediction",
        "reporting",
    }


async def _test_orchestrator_timeout_maps_to_stage_timeout_error() -> None:
    orchestrator = ValuationOrchestrator(session=None)  # type: ignore[arg-type]
    orchestrator._settings.orchestrator_ingestion_timeout_seconds = 0.01

    async def _slow_ingest(*, payload, request_id):  # noqa: ARG001
        await asyncio.sleep(0.05)
        return {}

    orchestrator._ingest = _slow_ingest  # type: ignore[method-assign]

    outcome = await orchestrator.execute(_payload(), request_id="req-timeout")

    assert outcome.status_code == 504
    assert outcome.payload["error_code"] == ErrorCode.STAGE_TIMEOUT.value
    assert outcome.payload["failed_at_stage"] == "ingestion"


async def _test_orchestrator_external_boundary_retries_then_succeeds() -> None:
    orchestrator = ValuationOrchestrator(session=None)  # type: ignore[arg-type]
    breaker = CircuitBreaker()
    calls = {"count": 0}

    async def _flaky_operation() -> str:
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("transient")
        return "ok"

    result = await orchestrator._run_external_boundary(
        stage="geocoding",
        breaker=breaker,
        operation=_flaky_operation,
    )

    assert result == "ok"
    assert calls["count"] == 2


async def _test_orchestrator_external_boundary_open_breaker_fails_fast() -> None:
    orchestrator = ValuationOrchestrator(session=None)  # type: ignore[arg-type]
    breaker = CircuitBreaker()

    breaker.record_failure()
    breaker.record_failure()
    breaker.record_failure()

    outcome = None
    try:
        await orchestrator._run_external_boundary(
            stage="analysis",
            breaker=breaker,
            operation=lambda: asyncio.sleep(0),
        )
    except Exception as exc:  # noqa: BLE001
        outcome = exc

    assert outcome is not None
    assert getattr(outcome, "error_code", None) == ErrorCode.DEPENDENCY_OUTAGE.value


async def _test_ingest_coordinates_enriches_city_from_reverse_geocode(monkeypatch) -> None:
    orchestrator = ValuationOrchestrator(session=None)  # type: ignore[arg-type]

    async def _fake_reverse_geocode(lat: float, lng: float):  # noqa: ARG001
        return {
            "city": "Pune",
            "state": "Maharashtra",
        }

    monkeypatch.setattr(
        "fincorp_engine.clients.geocoding.geocoding_client.reverse_geocode_coordinates",
        _fake_reverse_geocode,
    )

    normalized = await orchestrator._ingest(payload=_payload(), request_id="req-ingest")

    assert normalized["location"]["city"] == "Pune"
    assert normalized["location"]["state"] == "Maharashtra"


async def _test_ingest_legal_nlp_degrades_gracefully(monkeypatch) -> None:
    orchestrator = ValuationOrchestrator(session=None)  # type: ignore[arg-type]

    async def _failing_legal_nlp(legal_text: str, legal_status_indicator: str | None):  # noqa: ARG001
        raise RuntimeError("nlp provider unavailable")

    monkeypatch.setattr(
        "fincorp_engine.clients.legal_nlp.legal_nlp_client.analyze_legal_text",
        _failing_legal_nlp,
    )

    payload = ValuateRequest(
        coordinates={"lat": 18.5204, "lng": 73.8567},
        property_type="RESIDENTIAL",
        property_subtype="APARTMENT",
        carpet_area_sqft=950,
        age_years=11,
        legal_status_indicator="CLEAR",
        legal_context_text="Preliminary title report pending charge release deed check.",
    )

    normalized = await orchestrator._ingest(payload=payload, request_id="req-legal")
    legal_signal = normalized["property"]["optional"]["legal_signal"]

    assert legal_signal["source"] == "nlp"
    assert legal_signal["degraded"] is True
    assert legal_signal["legal_risk_score"] == 20.0
    assert "nlp_unavailable" in legal_signal["notes"]


def test_orchestrator_success_path_populates_timing_metadata() -> None:
    asyncio.run(_test_orchestrator_success_path_populates_timing_metadata())


def test_orchestrator_timeout_maps_to_stage_timeout_error() -> None:
    asyncio.run(_test_orchestrator_timeout_maps_to_stage_timeout_error())


def test_orchestrator_external_boundary_retries_then_succeeds() -> None:
    asyncio.run(_test_orchestrator_external_boundary_retries_then_succeeds())


def test_orchestrator_external_boundary_open_breaker_fails_fast() -> None:
    asyncio.run(_test_orchestrator_external_boundary_open_breaker_fails_fast())


def test_ingest_coordinates_enriches_city_from_reverse_geocode(monkeypatch) -> None:
    asyncio.run(_test_ingest_coordinates_enriches_city_from_reverse_geocode(monkeypatch))


def test_ingest_legal_nlp_degrades_gracefully(monkeypatch) -> None:
    asyncio.run(_test_ingest_legal_nlp_degrades_gracefully(monkeypatch))
