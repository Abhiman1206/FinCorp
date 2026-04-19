from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import numpy as np
import shap

from fincorp_engine.modules.prediction import PredictionService
from fincorp_engine.modules.prediction.quantiles import FEATURE_ORDER
from fincorp_engine.settings import get_settings


class ReportingService:
    """Assembles explainable, taxonomy-compliant valuation responses."""

    _RISK_TAXONOMY: dict[str, dict[str, str]] = {
        "SIZE_BELOW_LOCALITY_NORM": {
            "severity": "MEDIUM",
            "description": "Carpet area is below micro-market norms.",
        },
        "SIZE_ABOVE_LOCALITY_NORM": {
            "severity": "HIGH",
            "description": "Carpet area is above micro-market norms.",
        },
        "CONFIGURATION_ANOMALY": {
            "severity": "HIGH",
            "description": "Configuration deviates from dominant market inventory.",
        },
        "DISPUTED_LEGAL_STATUS": {
            "severity": "CRITICAL",
            "description": "Legal status is disputed and materially impacts liquidity.",
        },
        "RERA_REGISTRATION_UNVERIFIED": {
            "severity": "LOW",
            "description": "RERA registration could not be independently verified.",
        },
        "HIGH_MICRO_MARKET_COMPETITION": {
            "severity": "MEDIUM",
            "description": "High listing density indicates elevated competition.",
        },
        "LOW_MARKET_ABSORPTION": {
            "severity": "HIGH",
            "description": "Low absorption proxy indicates slower expected liquidation.",
        },
        "HIGH_AGE_DEPRECIATION_RISK": {
            "severity": "MEDIUM",
            "description": "Asset age profile may depress buyer demand.",
        },
        "FLOOR_ACCESSIBILITY_CONCERN": {
            "severity": "LOW",
            "description": "Floor and amenity profile may limit buyer pool.",
        },
        "SPARSE_COMPARABLE_DATA": {
            "severity": "MEDIUM",
            "description": "Sparse comparable data may increase valuation uncertainty.",
        },
        "CONFIDENCE_BELOW_THRESHOLD": {
            "severity": "HIGH",
            "description": "Prediction interval spread indicates lower confidence.",
        },
        "IMAGE_CONDITION_LOW_CONFIDENCE": {
            "severity": "MEDIUM",
            "description": "Image condition signal is low-confidence and used in degraded mode.",
        },
        "IMAGE_CONDITION_SIGNAL_CONFLICT": {
            "severity": "MEDIUM",
            "description": "Image condition signal conflicts with age-based depreciation profile.",
        },
        "TRANSIT_ACCESS_DEFICIT": {
            "severity": "MEDIUM",
            "description": "Poor transit proximity may reduce buyer demand and resale speed.",
        },
        "HEALTHCARE_ACCESS_DEFICIT": {
            "severity": "LOW",
            "description": "Limited hospital proximity may moderately affect marketability.",
        },
        "LEASEHOLD_SHORT_TENURE": {
            "severity": "HIGH",
            "description": "Lease tenure below 30 years materially impacts liquidity.",
        },
        "LEASEHOLD_EXPIRED_OR_UNMORTGAGEABLE": {
            "severity": "CRITICAL",
            "description": "Lease tenure is expired or effectively unmortgageable.",
        },
        "COMMERCIAL_INCOME_SIGNAL_MISSING": {
            "severity": "MEDIUM",
            "description": (
                "Commercial income signal is missing; valuation relies on comparables/cost."
            ),
        },
    }

    _DRIVER_DESCRIPTION_MAP: dict[str, str] = {
        "circle_rate_psf": "Circle rate baseline anchors locality-level pricing.",
        "ipi_score": "Location potential index captures accessibility and demand pull.",
        "neighbourhood_quality_score": "Neighbourhood quality influences buyer willingness to pay.",
        "carpet_area_sqft": "Carpet area has direct proportional influence on valuation.",
        "age_bracket_encoded": "Asset age profile influences obsolescence and liquidity.",
        "floor_ratio": "Floor-position profile affects marketability for buyer segments.",
        "configuration_fungibility_score": "Configuration fungibility reflects ease of resale.",
        "listing_density_score": "Listing density indicates micro-market competition pressure.",
        "absorption_proxy": "Absorption proxy signals expected liquidation speed.",
        "price_to_asking_ratio": "Price-to-asking ratio captures current market sentiment.",
        "property_type_encoded": "Property type encoding controls type-specific model response.",
        "city_tier_encoded": "City tier adjusts for macro liquidity and demand depth.",
    }

    def assemble_response(
        self,
        *,
        request_id: str,
        valuation_result: dict[str, Any],
        feature_vector: dict[str, Any],
        property_context: dict[str, Any],
        shap_driver_payload: list[dict[str, Any]],
    ) -> dict[str, Any]:
        risk_flags = self._build_risk_flags(
            fraud_flags=list(feature_vector.get("checks", {}).get("fraud_flags", [])),
            prediction_flags=list(valuation_result.get("risk_signals", [])),
            confidence_score=float(valuation_result["confidence_score"]),
            legal_status=str(property_context.get("legal_status_indicator", "UNKNOWN")),
            absorption_proxy=float(feature_vector.get("features", {}).get("absorption_proxy", 0.0)),
            sparse_data=bool(feature_vector.get("checks", {}).get("sparse_data", False)),
        )

        collateral_summary = self._build_structured_summary(
            rpi_classification=str(valuation_result["rpi_classification"]),
            confidence_score=float(valuation_result["confidence_score"]),
            requires_manual_review=bool(valuation_result["requires_manual_review"]),
            risk_flags=risk_flags,
            condition_adjustment=valuation_result.get("condition_adjustment", {}),
        )

        key_value_drivers = list(shap_driver_payload)
        condition_adjustment = valuation_result.get("condition_adjustment", {})
        if bool(condition_adjustment.get("applied", False)):
            impact = int(condition_adjustment.get("approximate_inr_impact", 0))
            if impact != 0:
                key_value_drivers.append(
                    {
                        "driver": "image_condition_signal",
                        "direction": "POSITIVE" if impact > 0 else "NEGATIVE",
                        "approximate_inr_impact": impact,
                        "description": (
                            "Image-derived condition signal adjusted valuation "
                            "within bounded limits."
                        ),
                    }
                )

        transit_distance = float(
            feature_vector.get("features", {}).get("distance_to_transit_m", 1500.0)
        )
        if transit_distance <= 600:
            key_value_drivers.append(
                {
                    "driver": "proximity_to_metro_station",
                    "direction": "POSITIVE",
                    "approximate_inr_impact": 250000,
                    "description": (
                        "Property is within 600m of a metro station, supporting "
                        "resale liquidity and value."
                    ),
                }
            )
        elif transit_distance >= 3000:
            key_value_drivers.append(
                {
                    "driver": "proximity_to_metro_station",
                    "direction": "NEGATIVE",
                    "approximate_inr_impact": -200000,
                    "description": (
                        "Property is distant from transit access, which may reduce "
                        "buyer demand and extend liquidation timelines."
                    ),
                }
            )

        return {
            "request_id": request_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "status": "SUCCESS",
            "market_value_range": valuation_result["market_value_range"],
            "distress_value_range": valuation_result["distress_value_range"],
            "resale_potential_index": valuation_result["resale_potential_index"],
            "rpi_classification": valuation_result["rpi_classification"],
            "estimated_time_to_liquidate_days": valuation_result[
                "estimated_time_to_liquidate_days"
            ],
            "confidence_score": valuation_result["confidence_score"],
            "requires_manual_review": valuation_result["requires_manual_review"],
            "key_value_drivers": key_value_drivers,
            "risk_flags": risk_flags,
            "collateral_summary": collateral_summary,
            "model_metadata": valuation_result["model_metadata"],
        }

    def build_shap_driver_payload(
        self,
        *,
        prediction_service: PredictionService,
        features: dict[str, Any],
    ) -> list[dict[str, Any]]:
        model = self._build_median_predictor(prediction_service)
        target_row = np.array([prediction_service.map_feature_vector(features)], dtype=float)
        background = self._build_background(target_row[0])

        explainer = shap.KernelExplainer(model, background)
        shap_values = explainer.shap_values(target_row, nsamples=64)
        values = np.array(shap_values, dtype=float).reshape(-1)

        ranked_indices = np.argsort(np.abs(values))[::-1][:5]
        drivers: list[dict[str, Any]] = []
        for index in ranked_indices:
            impact = int(round(float(values[index])))
            if impact == 0:
                impact = 1 if values[index] >= 0 else -1

            direction = "POSITIVE" if impact > 0 else "NEGATIVE"
            feature_name = FEATURE_ORDER[index]
            drivers.append(
                {
                    "driver": feature_name,
                    "direction": direction,
                    "approximate_inr_impact": impact,
                    "description": self._DRIVER_DESCRIPTION_MAP[feature_name],
                }
            )

        return drivers

    def _build_median_predictor(self, prediction_service: PredictionService):
        def predict(matrix: np.ndarray) -> np.ndarray:
            rows = np.atleast_2d(matrix)
            outputs: list[float] = []
            for row in rows:
                adapter_features = self._to_adapter_features(row)
                quantiles = prediction_service._adapter.predict(features=adapter_features)
                outputs.append(float(quantiles.median_estimate))
            return np.array(outputs, dtype=float)

        return predict

    def _build_background(self, row: np.ndarray) -> np.ndarray:
        # Build a tiny local background cloud around the current point for stable local SHAP.
        baseline = row.astype(float)
        lower = baseline * 0.95
        upper = baseline * 1.05
        return np.vstack([baseline, lower, upper])

    def _to_adapter_features(self, row: np.ndarray) -> dict[str, float]:
        vector = {name: float(row[idx]) for idx, name in enumerate(FEATURE_ORDER)}
        return {
            "circle_rate_psf": vector["circle_rate_psf"] * 10_000.0,
            "ipi_score": vector["ipi_score"] * 100.0,
            "neighbourhood_quality_score": vector["neighbourhood_quality_score"] * 100.0,
            "carpet_area_sqft": vector["carpet_area_sqft"] * 1_000.0,
            "age_bracket_encoded": int(round(vector["age_bracket_encoded"])),
            "floor_ratio": vector["floor_ratio"],
            "configuration_fungibility_score": vector["configuration_fungibility_score"],
            "listing_density_score": vector["listing_density_score"],
            "absorption_proxy": vector["absorption_proxy"],
            "price_to_asking_ratio": vector["price_to_asking_ratio"],
            "property_type_encoded": int(round(vector["property_type_encoded"])),
            "city_tier_encoded": int(round(vector["city_tier_encoded"])),
        }

    def _build_risk_flags(
        self,
        *,
        fraud_flags: list[dict[str, Any]],
        prediction_flags: list[dict[str, Any]],
        confidence_score: float,
        legal_status: str,
        absorption_proxy: float,
        sparse_data: bool,
    ) -> list[dict[str, str]]:
        flags: list[dict[str, str]] = []
        added_codes: set[str] = set()

        for raw_flag in [*fraud_flags, *prediction_flags]:
            code = str(raw_flag.get("flag_code", "")).strip()
            if not code or code not in self._RISK_TAXONOMY or code in added_codes:
                continue

            taxonomy_entry = self._RISK_TAXONOMY[code]
            flags.append(
                {
                    "flag_code": code,
                    "severity": taxonomy_entry["severity"],
                    "description": str(
                        raw_flag.get("description") or taxonomy_entry["description"]
                    ),
                }
            )
            added_codes.add(code)

        if (
            confidence_score < get_settings().prediction_confidence_threshold
            and "CONFIDENCE_BELOW_THRESHOLD" not in added_codes
        ):
            flags.append(self._taxon_flag("CONFIDENCE_BELOW_THRESHOLD"))
            added_codes.add("CONFIDENCE_BELOW_THRESHOLD")

        if legal_status == "DISPUTED" and "DISPUTED_LEGAL_STATUS" not in added_codes:
            flags.append(self._taxon_flag("DISPUTED_LEGAL_STATUS"))
            added_codes.add("DISPUTED_LEGAL_STATUS")

        if absorption_proxy < 0.30 and "LOW_MARKET_ABSORPTION" not in added_codes:
            flags.append(self._taxon_flag("LOW_MARKET_ABSORPTION"))
            added_codes.add("LOW_MARKET_ABSORPTION")

        if sparse_data and "SPARSE_COMPARABLE_DATA" not in added_codes:
            flags.append(self._taxon_flag("SPARSE_COMPARABLE_DATA"))

        return flags

    def _taxon_flag(self, code: str) -> dict[str, str]:
        entry = self._RISK_TAXONOMY[code]
        return {
            "flag_code": code,
            "severity": entry["severity"],
            "description": entry["description"],
        }

    def _build_structured_summary(
        self,
        *,
        rpi_classification: str,
        confidence_score: float,
        requires_manual_review: bool,
        risk_flags: list[dict[str, str]],
        condition_adjustment: dict[str, Any],
    ) -> str:
        review_recommendation = (
            "MANUAL_REVIEW_REQUIRED"
            if requires_manual_review
            else "STRAIGHT_THROUGH_REVIEW"
        )
        third_sentence = (
            f"{len(risk_flags)} risk flag(s) were raised and "
            f"{review_recommendation} applies"
        )
        if bool(condition_adjustment.get("applied", False)):
            direction = (
                "positive"
                if int(condition_adjustment.get("approximate_inr_impact", 0)) > 0
                else "negative"
            )
            third_sentence += f", with a {direction} image-condition adjustment"
        return (
            f"Collateral is classified as {rpi_classification}. "
            f"Confidence score is {int(round(confidence_score * 100))}%. "
            f"{third_sentence}."
        )
