from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

from opentelemetry.trace import Status, StatusCode
from sqlalchemy.ext.asyncio import AsyncSession

from fincorp_engine.api.schemas.requests import PropertyType, ValuateRequest
from fincorp_engine.clients.geocoding import geocoding_client
from fincorp_engine.clients.legal_nlp import legal_nlp_client
from fincorp_engine.clients.vision import vision_client
from fincorp_engine.modules.analysis import AnalysisService
from fincorp_engine.modules.prediction import PredictionService
from fincorp_engine.modules.reporting import ReportingService
from fincorp_engine.observability import (
    get_tracer,
    record_orchestrator_stage,
    record_reverse_geocode_enrichment,
)
from fincorp_engine.orchestrator.error_registry import ErrorCode
from fincorp_engine.orchestrator.errors import (
    OrchestratorError,
    dependency_outage_error,
    model_inference_error,
    orchestrator_error,
    timeout_error,
)
from fincorp_engine.orchestrator.policies import CircuitBreaker, RetryPolicy, run_with_retries
from fincorp_engine.repositories.reference_repository import ReferenceRepository
from fincorp_engine.settings import get_settings

logger = logging.getLogger(__name__)


@dataclass
class OrchestrationOutcome:
    status_code: int
    status: str
    payload: dict[str, Any]
    stage_timings: dict[str, int]
    total_elapsed_ms: int


@dataclass
class StageContext:
    request_id: str
    stage_timings: dict[str, int] = field(default_factory=dict)


class ValuationOrchestrator:
    _geocode_breaker = CircuitBreaker()
    _analysis_breaker = CircuitBreaker()
    _vision_breaker = CircuitBreaker()
    _legal_nlp_breaker = CircuitBreaker()

    def __init__(self, *, session: AsyncSession) -> None:
        self._settings = get_settings()
        self._session = session
        self._retry_policy = RetryPolicy.from_settings()
        self._tracer = get_tracer("fincorp_engine.orchestrator")

    async def execute(self, payload: ValuateRequest, *, request_id: str) -> OrchestrationOutcome:
        started = perf_counter()
        ctx = StageContext(request_id=request_id)

        try:
            normalized_request = await self._run_stage(
                "ingestion",
                lambda: self._ingest(payload=payload, request_id=request_id),
                timeout_s=self._settings.orchestrator_ingestion_timeout_seconds,
                ctx=ctx,
            )

            analysis_result = await self._run_stage(
                "analysis",
                lambda: self._run_external_boundary(
                    stage="analysis",
                    breaker=self._analysis_breaker,
                    operation=lambda: self._analyze(normalized_request=normalized_request),
                ),
                timeout_s=self._settings.orchestrator_analysis_timeout_seconds,
                ctx=ctx,
            )

            prediction_result = await self._run_stage(
                "prediction",
                lambda: self._predict(
                    normalized_request=normalized_request,
                    analysis_result=analysis_result,
                ),
                timeout_s=self._settings.orchestrator_prediction_timeout_seconds,
                ctx=ctx,
            )

            response_payload = await self._run_stage(
                "reporting",
                lambda: self._report(
                    request_id=request_id,
                    normalized_request=normalized_request,
                    analysis_result=analysis_result,
                    prediction_result=prediction_result,
                ),
                timeout_s=self._settings.orchestrator_reporting_timeout_seconds,
                ctx=ctx,
            )

            total_elapsed_ms = int((perf_counter() - started) * 1000)
            response_payload["stage_timings"] = dict(ctx.stage_timings)
            response_payload["total_elapsed_ms"] = total_elapsed_ms

            return OrchestrationOutcome(
                status_code=200,
                status="SUCCESS",
                payload=response_payload,
                stage_timings=dict(ctx.stage_timings),
                total_elapsed_ms=total_elapsed_ms,
            )
        except OrchestratorError as exc:
            total_elapsed_ms = int((perf_counter() - started) * 1000)
            error_payload = {
                "error_code": exc.error_code,
                "message": exc.message,
                "request_id": request_id,
                "failed_at_stage": exc.stage,
                "stage_timings": dict(ctx.stage_timings),
                "elapsed_before_failure_ms": total_elapsed_ms,
                "total_elapsed_ms": total_elapsed_ms,
            }
            return OrchestrationOutcome(
                status_code=exc.http_status,
                status=exc.error_code,
                payload=error_payload,
                stage_timings=dict(ctx.stage_timings),
                total_elapsed_ms=total_elapsed_ms,
            )

    async def _run_stage(
        self,
        stage: str,
        operation,
        *,
        timeout_s: float,
        ctx: StageContext,
    ):
        stage_started = perf_counter()
        span = self._tracer.start_span(f"orchestrator.{stage}")
        span.set_attribute("fincorp.request_id", ctx.request_id)
        span.set_attribute("fincorp.stage", stage)
        try:
            result = await asyncio.wait_for(operation(), timeout=timeout_s)
            elapsed_ms = int((perf_counter() - stage_started) * 1000)
            ctx.stage_timings[stage] = elapsed_ms
            record_orchestrator_stage(stage=stage, outcome="success", elapsed_ms=elapsed_ms)
            logger.info(
                "request_id=%s stage=%s status=success elapsed_ms=%s",
                ctx.request_id,
                stage,
                elapsed_ms,
            )
            return result
        except TimeoutError as exc:
            elapsed_ms = int((perf_counter() - stage_started) * 1000)
            ctx.stage_timings[stage] = elapsed_ms
            record_orchestrator_stage(stage=stage, outcome="timeout", elapsed_ms=elapsed_ms)
            span.set_status(Status(StatusCode.ERROR))
            span.add_event("stage_timeout", {"elapsed_ms": elapsed_ms})
            logger.error(
                "request_id=%s stage=%s status=timeout elapsed_ms=%s",
                ctx.request_id,
                stage,
                elapsed_ms,
            )
            raise timeout_error(stage=stage) from exc
        except Exception as exc:
            elapsed_ms = int((perf_counter() - stage_started) * 1000)
            ctx.stage_timings[stage] = elapsed_ms
            record_orchestrator_stage(stage=stage, outcome="error", elapsed_ms=elapsed_ms)
            span.set_status(Status(StatusCode.ERROR))
            span.record_exception(exc)
            logger.error(
                "request_id=%s stage=%s status=error elapsed_ms=%s",
                ctx.request_id,
                stage,
                elapsed_ms,
            )
            raise
        finally:
            span.end()

    async def _ingest(self, *, payload: ValuateRequest, request_id: str) -> dict[str, Any]:
        if not payload.address and payload.coordinates is None:
            raise orchestrator_error(
                error_code=ErrorCode.MISSING_MANDATORY_FIELD,
                stage="ingestion",
            )

        if payload.property_type is PropertyType.INDUSTRIAL:
            raise orchestrator_error(
                error_code=ErrorCode.UNSUPPORTED_PROPERTY_TYPE,
                stage="ingestion",
            )

        location: dict[str, float | str]
        if payload.coordinates is not None:
            city = ""
            state = ""
            try:
                reverse_geocode = await self._run_external_boundary(
                    stage="geocoding",
                    breaker=self._geocode_breaker,
                    operation=lambda: geocoding_client.reverse_geocode_coordinates(
                        lat=payload.coordinates.lat,
                        lng=payload.coordinates.lng,
                    ),
                )
                if reverse_geocode is not None:
                    city = str(reverse_geocode.get("city", ""))
                    state = str(reverse_geocode.get("state", ""))
                    record_reverse_geocode_enrichment(
                        outcome="hit" if city or state else "miss"
                    )
                else:
                    record_reverse_geocode_enrichment(outcome="miss")
            except OrchestratorError:
                # Coordinate inputs remain valid even if reverse geocoding is unavailable.
                city = ""
                state = ""
                record_reverse_geocode_enrichment(outcome="error")

            location = {
                "lat": payload.coordinates.lat,
                "lng": payload.coordinates.lng,
                "city": city,
                "state": state,
                "address_raw": payload.address or "",
            }
        else:
            geocoded = await self._run_external_boundary(
                stage="geocoding",
                breaker=self._geocode_breaker,
                operation=lambda: geocoding_client.geocode_address(payload.address or ""),
            )

            if geocoded is None:
                raise orchestrator_error(
                    error_code=ErrorCode.GEOCODING_FAILED,
                    stage="geocoding",
                )

            location = {
                "lat": geocoded["lat"],
                "lng": geocoded["lng"],
                "city": geocoded.get("city", ""),
                "state": geocoded.get("state", ""),
                "address_raw": payload.address or "",
            }

        tenure_type_value = (
            payload.tenure_type.value if payload.tenure_type is not None else None
        )
        lease_years_remaining = payload.lease_years_remaining
        lease_detected_by: list[str] = []

        legal_context_text = payload.legal_context_text or ""
        if tenure_type_value is None and legal_context_text:
            lowered = legal_context_text.lower()
            if "leasehold" in lowered:
                tenure_type_value = "LEASEHOLD"
                lease_detected_by.append("legal_context_keyword")
            elif "freehold" in lowered:
                tenure_type_value = "FREEHOLD"
                lease_detected_by.append("legal_context_keyword")

        if (
            lease_years_remaining is None
            and tenure_type_value == "LEASEHOLD"
            and legal_context_text
        ):
            years_match = re.search(
                r"(\d{1,3})\s*(?:years|year|yrs|yr)",
                legal_context_text.lower(),
            )
            if years_match is not None:
                lease_years_remaining = int(years_match.group(1))
                lease_detected_by.append("legal_context_duration")

        leasehold_signal = {
            "tenure_type": tenure_type_value,
            "lease_years_remaining": lease_years_remaining,
            "detected_by": lease_detected_by,
        }

        if not geocoding_client.is_within_coverage(float(location["lat"]), float(location["lng"])):
            raise orchestrator_error(
                error_code=ErrorCode.LOCATION_OUTSIDE_COVERAGE,
                stage="ingestion",
            )

        images_payload = [img.model_dump(mode="json") for img in (payload.images or [])]
        condition_signal = {
            "source": "none",
            "condition_score": 50.0,
            "confidence": 0.0,
            "degraded": False,
            "notes": [],
        }
        if images_payload:
            try:
                condition_signal = await self._run_external_boundary(
                    stage="vision",
                    breaker=self._vision_breaker,
                    operation=lambda: vision_client.analyze_property_images(images_payload),
                )
            except OrchestratorError:
                # Image scoring is optional in Phase 2 track 1. Degrade gracefully.
                condition_signal = {
                    "source": "image",
                    "condition_score": 50.0,
                    "confidence": 0.0,
                    "degraded": True,
                    "notes": ["vision_unavailable"],
                }

        legal_status_value = (
            payload.legal_status_indicator.value
            if payload.legal_status_indicator is not None
            else None
        )
        legal_signal = {
            "source": "none",
            "legal_risk_score": self._baseline_legal_risk(legal_status_value),
            "confidence": 0.0,
            "degraded": False,
            "notes": [],
        }
        if payload.legal_context_text:
            try:
                legal_signal = await self._run_external_boundary(
                    stage="legal_nlp",
                    breaker=self._legal_nlp_breaker,
                    operation=lambda: legal_nlp_client.analyze_legal_text(
                        payload.legal_context_text or "",
                        legal_status_value,
                    ),
                )
            except OrchestratorError:
                # NLP legal parsing is optional in Track-3. Degrade gracefully.
                legal_signal = {
                    "source": "nlp",
                    "legal_risk_score": self._baseline_legal_risk(legal_status_value),
                    "confidence": 0.0,
                    "degraded": True,
                    "notes": ["nlp_unavailable"],
                }

        return {
            "request_id": request_id,
            "tenant_id": "default",
            "location": {
                "lat": location["lat"],
                "lng": location["lng"],
                "address_raw": location["address_raw"],
                "city": location["city"],
                "state": location["state"],
            },
            "property": {
                "type": payload.property_type.value,
                "subtype": payload.property_subtype.value,
                "carpet_area_sqft": payload.carpet_area_sqft,
                "age_years": payload.age_years,
                "optional": {
                    "floor_number": payload.floor_number,
                    "total_floors": payload.total_floors,
                    "has_lift": payload.has_lift,
                    "occupancy_status": payload.occupancy_status,
                    "monthly_rent_inr": payload.monthly_rent_inr,
                    "tenure_type": payload.tenure_type,
                    "lease_years_remaining": payload.lease_years_remaining,
                    "legal_status_indicator": payload.legal_status_indicator,
                    "legal_signal": legal_signal,
                    "leasehold_signal": leasehold_signal,
                    "rera_registered": payload.rera_registered,
                    "built_up_area_sqft": payload.built_up_area_sqft,
                    "images": images_payload,
                    "condition_signal": condition_signal,
                    "caller_reference_id": payload.caller_reference_id,
                },
            },
            "validation": {
                "is_valid": True,
                "warnings": [],
            },
        }

    async def _analyze(self, *, normalized_request: dict[str, Any]) -> dict[str, Any]:
        reference_repository = ReferenceRepository(self._session)
        analysis_service = AnalysisService(reference_repository=reference_repository)
        try:
            return await analysis_service.build_features(normalized_request)
        except OrchestratorError:
            raise
        except Exception as exc:
            raise orchestrator_error(
                error_code=ErrorCode.ANALYSIS_FAILED,
                stage="analysis",
            ) from exc

    async def _predict(
        self,
        *,
        normalized_request: dict[str, Any],
        analysis_result: dict[str, Any],
    ) -> dict[str, Any]:
        location = normalized_request["location"]
        property_data = normalized_request["property"]
        optional = property_data["optional"]

        try:
            prediction_service = PredictionService()
            enriched_feature_vector = dict(analysis_result["feature_vector"])
            enriched_features = dict(enriched_feature_vector.get("features", {}))
            condition_signal = optional.get("condition_signal") or {}
            legal_signal = optional.get("legal_signal") or {}
            enriched_features.setdefault(
                "condition_score",
                float(condition_signal.get("condition_score", 50.0)),
            )
            enriched_features.setdefault(
                "condition_confidence",
                float(condition_signal.get("confidence", 0.0)),
            )
            enriched_features.setdefault(
                "condition_degraded",
                bool(condition_signal.get("degraded", False)),
            )
            enriched_features.setdefault(
                "condition_source",
                str(condition_signal.get("source", "none")),
            )
            enriched_features.setdefault(
                "legal_signal_risk",
                float(
                    legal_signal.get(
                        "legal_risk_score",
                        self._baseline_legal_risk(
                            optional["legal_status_indicator"].value
                            if optional["legal_status_indicator"] is not None
                            else None
                        ),
                    )
                ),
            )
            enriched_features.setdefault(
                "legal_signal_confidence",
                float(legal_signal.get("confidence", 0.0)),
            )
            enriched_features.setdefault(
                "legal_signal_source",
                str(legal_signal.get("source", "none")),
            )
            enriched_features.setdefault(
                "legal_signal_degraded",
                bool(legal_signal.get("degraded", False)),
            )
            enriched_feature_vector["features"] = enriched_features

            prediction_result = prediction_service.compute(
                feature_vector=enriched_feature_vector,
                property_context={
                    "property_type": property_data["type"],
                    "subtype": property_data["subtype"],
                    "monthly_rent_inr": optional.get("monthly_rent_inr"),
                    "carpet_area_sqft": property_data["carpet_area_sqft"],
                    "legal_status_indicator": optional["legal_status_indicator"].value
                    if optional["legal_status_indicator"] is not None
                    else "UNKNOWN",
                    "age_years": property_data["age_years"],
                    "city": str(location.get("city", "")),
                    "tenure_type": optional["tenure_type"].value
                    if optional.get("tenure_type") is not None
                    else (optional.get("leasehold_signal") or {}).get("tenure_type"),
                    "lease_years_remaining": optional.get("lease_years_remaining")
                    if optional.get("lease_years_remaining") is not None
                    else (optional.get("leasehold_signal") or {}).get("lease_years_remaining"),
                    "condition_source": str(condition_signal.get("source", "none")),
                    "condition_degraded": bool(condition_signal.get("degraded", False)),
                    "legal_signal_source": str(legal_signal.get("source", "none")),
                    "legal_signal_degraded": bool(legal_signal.get("degraded", False)),
                },
            )
            return {
                "prediction_service": prediction_service,
                "prediction_result": prediction_result,
            }
        except Exception as exc:
            raise model_inference_error(stage="prediction") from exc

    async def _report(
        self,
        *,
        request_id: str,
        normalized_request: dict[str, Any],
        analysis_result: dict[str, Any],
        prediction_result: dict[str, Any],
    ) -> dict[str, Any]:
        property_data = normalized_request["property"]
        optional = property_data["optional"]
        location = normalized_request["location"]

        try:
            reporting_service = ReportingService()
            shap_driver_payload = reporting_service.build_shap_driver_payload(
                prediction_service=prediction_result["prediction_service"],
                features=analysis_result["feature_vector"]["features"],
            )

            return reporting_service.assemble_response(
                request_id=request_id,
                valuation_result=prediction_result["prediction_result"],
                feature_vector=analysis_result["feature_vector"],
                property_context={
                    "subtype": property_data["subtype"],
                    "legal_status_indicator": optional["legal_status_indicator"].value
                    if optional["legal_status_indicator"] is not None
                    else "UNKNOWN",
                    "age_years": property_data["age_years"],
                    "city": str(location.get("city", "")),
                },
                shap_driver_payload=shap_driver_payload,
            )
        except Exception as exc:
            raise model_inference_error(stage="reporting") from exc

    async def _run_external_boundary(
        self,
        *,
        stage: str,
        breaker: CircuitBreaker,
        operation,
    ):
        if breaker.is_open():
            raise dependency_outage_error(stage=stage)

        def _is_retryable(exc: Exception) -> bool:
            return not isinstance(exc, OrchestratorError) or exc.retryable

        try:
            value, attempts = await run_with_retries(
                operation,
                retry_policy=self._retry_policy,
                is_retryable=_is_retryable,
            )
            breaker.record_success()
            if attempts > 1:
                logger.warning(
                    "stage=%s retry_attempts=%s breaker_state=%s",
                    stage,
                    attempts,
                    breaker.state,
                )
            return value
        except Exception as exc:
            breaker.record_failure()
            if isinstance(exc, OrchestratorError):
                raise
            raise dependency_outage_error(stage=stage) from exc

    def _baseline_legal_risk(self, legal_status_indicator: str | None) -> float:
        if legal_status_indicator == "CLEAR":
            return 20.0
        if legal_status_indicator == "SUSPECTED_ENCUMBRANCE":
            return 58.0
        if legal_status_indicator == "DISPUTED":
            return 85.0
        return 45.0