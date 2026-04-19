from __future__ import annotations

from dataclasses import dataclass

from fincorp_engine.modules.prediction.quantiles import (
    ArtifactQuantileAdapter,
    DeterministicQuantileAdapter,
    map_feature_vector,
)
from fincorp_engine.observability import record_proximity_signal_usage
from fincorp_engine.settings import get_settings


@dataclass(frozen=True)
class DiscountRange:
    min_pct: float
    max_pct: float


class PredictionService:
    """Deterministic Phase 5 prediction engine with a model-adapter seam."""

    _BASE_DISCOUNT_BY_SUBTYPE: dict[str, DiscountRange] = {
        "APARTMENT": DiscountRange(12.0, 18.0),
        "VILLA": DiscountRange(18.0, 25.0),
        "INDEPENDENT_HOUSE": DiscountRange(18.0, 25.0),
        "PLOT": DiscountRange(20.0, 28.0),
        "SHOP": DiscountRange(22.0, 30.0),
        "WAREHOUSE": DiscountRange(28.0, 40.0),
    }

    def __init__(
        self,
        *,
        enable_artifact_adapter: bool | None = None,
        quantile_artifact_path: str | None = None,
        fallback_on_adapter_error: bool | None = None,
    ) -> None:
        settings = get_settings()
        self._fallback_adapter = DeterministicQuantileAdapter()
        self._adapter = self._fallback_adapter
        self._adapter_load_error: str | None = None

        use_artifact = (
            enable_artifact_adapter
            if enable_artifact_adapter is not None
            else settings.prediction_enable_artifact_adapter
        )
        artifact_path = (
            quantile_artifact_path
            if quantile_artifact_path is not None
            else settings.prediction_quantile_artifact_path
        )
        allow_fallback = (
            fallback_on_adapter_error
            if fallback_on_adapter_error is not None
            else settings.prediction_fallback_on_adapter_error
        )

        if use_artifact and artifact_path:
            try:
                self._adapter = ArtifactQuantileAdapter.from_json_file(artifact_path)
            except Exception as exc:
                self._adapter_load_error = str(exc)
                if not allow_fallback:
                    raise

    def map_feature_vector(self, features: dict) -> list[float]:
        return map_feature_vector(features)

    def compute(self, *, feature_vector: dict, property_context: dict) -> dict:
        features = feature_vector.get("features", {})
        checks = feature_vector.get("checks", {})

        area = max(float(features.get("carpet_area_sqft", 0.0)), 1.0)
        circle_rate_psf = max(float(features.get("circle_rate_psf", 0.0)), 0.0)
        floor_value = circle_rate_psf * area

        quantiles = self._adapter.predict(features=features)
        lower_bound = quantiles.lower_bound
        median_estimate = quantiles.median_estimate
        upper_bound = quantiles.upper_bound
        lower_bound = max(lower_bound, floor_value)
        median_estimate = max(median_estimate, lower_bound)
        upper_bound = max(upper_bound, median_estimate)
        upper_cap = lower_bound * 2.5
        upper_bound = min(upper_bound, upper_cap)
        if upper_bound < median_estimate:
            median_estimate = upper_bound

        (
            lower_bound,
            median_estimate,
            upper_bound,
            condition_adjustment,
        ) = self._apply_condition_adjustment(
            lower_bound=lower_bound,
            median_estimate=median_estimate,
            upper_bound=upper_bound,
            floor_value=floor_value,
            features=features,
        )

        (
            lower_bound,
            median_estimate,
            upper_bound,
            commercial_valuation_context,
        ) = self._apply_commercial_valuation(
            lower_bound=lower_bound,
            median_estimate=median_estimate,
            upper_bound=upper_bound,
            floor_value=floor_value,
            property_context=property_context,
        )

        confidence_score = self._derive_confidence(
            lower_bound=lower_bound,
            median_estimate=median_estimate,
            upper_bound=upper_bound,
        )
        requires_manual_review = confidence_score < get_settings().prediction_confidence_threshold

        rpi_score = self._compute_rpi(features=features, property_context=property_context)
        rpi_classification = self._classify_rpi(rpi_score)

        discount_min, discount_max, discount_applied = self._compute_discount(
            rpi_score=rpi_score,
            features=features,
            property_context=property_context,
            condition_adjustment=condition_adjustment,
        )

        distress_lower = max(0.0, lower_bound * (1 - discount_max / 100.0))
        distress_upper = max(0.0, upper_bound * (1 - discount_min / 100.0))
        # Enforce the acceptance invariant that distress upper remains below market lower.
        distress_upper = min(distress_upper, max(lower_bound - 1.0, 0.0))
        distress_lower = min(distress_lower, distress_upper)

        ttl_lower, ttl_upper = self._estimate_ttl(
            rpi_score=rpi_score,
            features=features,
            property_context=property_context,
            condition_adjustment=condition_adjustment,
        )

        risk_flags = self._build_risk_flags(
            fraud_flags=checks.get("fraud_flags", []),
            confidence_score=confidence_score,
            legal_status=str(property_context.get("legal_status_indicator", "")),
            absorption_proxy=float(features.get("absorption_proxy", 0.0)),
            sparse_data=bool(checks.get("sparse_data", False)),
            condition_score=float(features.get("condition_score", 50.0)),
            condition_confidence=float(features.get("condition_confidence", 0.0)),
            condition_source=str(features.get("condition_source", "none")),
            legal_signal_risk=float(features.get("legal_signal_risk", 45.0)),
            legal_signal_confidence=float(features.get("legal_signal_confidence", 0.0)),
            legal_signal_source=str(features.get("legal_signal_source", "none")),
            legal_signal_degraded=bool(features.get("legal_signal_degraded", False)),
            age_years=int(property_context.get("age_years", 0) or 0),
            tenure_type=str(property_context.get("tenure_type", "") or ""),
            lease_years_remaining=property_context.get("lease_years_remaining"),
            property_context=property_context,
            features=features,
        )

        return {
            "market_value_range": {
                "lower_bound_inr": int(round(lower_bound)),
                "median_estimate_inr": int(round(median_estimate)),
                "upper_bound_inr": int(round(upper_bound)),
                "currency": "INR",
            },
            "distress_value_range": {
                "lower_bound_inr": int(round(distress_lower)),
                "upper_bound_inr": int(round(distress_upper)),
                "liquidity_discount_applied_pct": round(discount_applied, 2),
                "currency": "INR",
            },
            "resale_potential_index": int(round(rpi_score)),
            "rpi_classification": rpi_classification,
            "estimated_time_to_liquidate_days": {
                "lower_bound": ttl_lower,
                "upper_bound": ttl_upper,
            },
            "confidence_score": round(confidence_score, 4),
            "requires_manual_review": requires_manual_review,
            "risk_signals": risk_flags,
            "condition_adjustment": condition_adjustment,
            "commercial_valuation_context": commercial_valuation_context,
            "model_metadata": {
                "avm_model_version": self._adapter.model_version,
                "rpi_model_version": get_settings().prediction_rpi_model_version,
                "data_snapshot_date": get_settings().reference_snapshot_date,
                "circle_rate_reference": get_settings().prediction_circle_rate_reference,
            },
        }

    def _apply_commercial_valuation(
        self,
        *,
        lower_bound: float,
        median_estimate: float,
        upper_bound: float,
        floor_value: float,
        property_context: dict,
    ) -> tuple[float, float, float, dict]:
        property_type = str(property_context.get("property_type", "RESIDENTIAL"))
        subtype = str(property_context.get("subtype", "APARTMENT"))
        is_commercial = property_type == "COMMERCIAL" or subtype in {"SHOP", "WAREHOUSE"}

        context = {
            "applied": False,
            "method": "not_applicable",
            "income_value_inr": 0,
            "comparable_value_inr": int(round(median_estimate)),
            "cost_value_inr": int(round(floor_value)),
            "blended_value_inr": int(round(median_estimate)),
        }
        if not is_commercial:
            return lower_bound, median_estimate, upper_bound, context

        monthly_rent = float(property_context.get("monthly_rent_inr", 0.0) or 0.0)
        cap_rate = 0.08 if subtype == "SHOP" else 0.10
        income_value = (monthly_rent * 12.0 / cap_rate) if monthly_rent > 0 else 0.0
        comparable_value = median_estimate
        cost_factor = 1.08 if subtype == "SHOP" else 0.95
        cost_value = floor_value * cost_factor

        if income_value > 0:
            weights = {"income": 0.45, "comparable": 0.40, "cost": 0.15}
        else:
            weights = {"income": 0.00, "comparable": 0.70, "cost": 0.30}

        blended_value = (
            (income_value * weights["income"])
            + (comparable_value * weights["comparable"])
            + (cost_value * weights["cost"])
        )

        original_median = max(median_estimate, 1.0)
        interval_ratio = self._clamp((upper_bound - lower_bound) / original_median, 0.08, 0.60)
        adjusted_median = max(floor_value, (0.60 * median_estimate) + (0.40 * blended_value))
        adjusted_lower = max(floor_value, adjusted_median * (1.0 - (interval_ratio / 2.0)))
        adjusted_upper = max(adjusted_median, adjusted_median * (1.0 + (interval_ratio / 2.0)))
        adjusted_upper = min(adjusted_upper, adjusted_lower * 2.5)
        adjusted_median = min(adjusted_median, adjusted_upper)

        context = {
            "applied": True,
            "method": "income_comparable_cost_blend",
            "income_value_inr": int(round(income_value)),
            "comparable_value_inr": int(round(comparable_value)),
            "cost_value_inr": int(round(cost_value)),
            "blended_value_inr": int(round(blended_value)),
        }
        return adjusted_lower, adjusted_median, adjusted_upper, context

    def _apply_condition_adjustment(
        self,
        *,
        lower_bound: float,
        median_estimate: float,
        upper_bound: float,
        floor_value: float,
        features: dict,
    ) -> tuple[float, float, float, dict]:
        score = float(features.get("condition_score", 50.0))
        confidence = float(features.get("condition_confidence", 0.0))
        source = str(features.get("condition_source", "none"))
        degraded = bool(features.get("condition_degraded", False))

        adjustment = {
            "applied": False,
            "source": source,
            "score": round(score, 2),
            "confidence": round(confidence, 4),
            "degraded": degraded,
            "adjustment_pct": 0.0,
            "approximate_inr_impact": 0,
        }
        if source != "image" or confidence < 0.35:
            return lower_bound, median_estimate, upper_bound, adjustment

        quality_shift = self._clamp((score - 50.0) / 50.0, -1.0, 1.0)
        adjustment_pct = quality_shift * 0.08 * self._clamp(confidence, 0.0, 1.0)
        multiplier = 1.0 + adjustment_pct
        original_median = median_estimate

        lower_bound = max(0.0, lower_bound * multiplier)
        median_estimate = max(0.0, median_estimate * multiplier)
        upper_bound = max(0.0, upper_bound * multiplier)

        lower_bound = max(lower_bound, floor_value)
        median_estimate = max(median_estimate, lower_bound)
        upper_bound = max(upper_bound, median_estimate)
        upper_bound = min(upper_bound, lower_bound * 2.5)
        median_estimate = min(median_estimate, upper_bound)

        adjustment.update(
            {
                "applied": True,
                "adjustment_pct": round(adjustment_pct * 100.0, 4),
                "approximate_inr_impact": int(round(median_estimate - original_median)),
            }
        )
        return lower_bound, median_estimate, upper_bound, adjustment

    def _derive_confidence(
        self, *, lower_bound: float, median_estimate: float, upper_bound: float
    ) -> float:
        safe_median = max(median_estimate, 1.0)
        confidence = 1.0 - ((upper_bound - lower_bound) / safe_median)
        return self._clamp(confidence, 0.0, 1.0)

    def _compute_rpi(self, *, features: dict, property_context: dict) -> float:
        location_score = self._clamp(
            (
                float(features.get("ipi_score", 50.0))
                + float(features.get("neighbourhood_quality_score", 50.0))
            )
            / 2,
            0.0,
            100.0,
        )
        fungibility_score = self._clamp(
            float(features.get("configuration_fungibility_score", 0.7)) * 100, 0.0, 100.0
        )

        absorption_component = self._clamp(
            float(features.get("absorption_proxy", 0.5)) * 100, 0.0, 100.0
        )
        density_component = self._clamp(
            (1 - float(features.get("listing_density_score", 0.5))) * 100, 0.0, 100.0
        )
        market_absorption_score = self._clamp(
            (absorption_component * 0.7) + (density_component * 0.3), 0.0, 100.0
        )

        age_years = int(property_context.get("age_years", 0) or 0)
        if age_years <= 5:
            condition_score = 90.0
        elif age_years <= 15:
            condition_score = 72.0
        else:
            condition_score = 52.0

        legal_status = str(property_context.get("legal_status_indicator", "UNKNOWN"))
        legal_score_map = {
            "CLEAR": 92.0,
            "SUSPECTED_ENCUMBRANCE": 58.0,
            "DISPUTED": 25.0,
            "UNKNOWN": 65.0,
            "NONE": 65.0,
        }
        legal_clarity_score = legal_score_map.get(legal_status, 65.0)
        legal_signal_source = str(features.get("legal_signal_source", "none"))
        legal_signal_confidence = float(features.get("legal_signal_confidence", 0.0))
        legal_signal_risk = float(features.get("legal_signal_risk", 45.0))
        if legal_signal_source == "nlp" and legal_signal_confidence >= 0.35:
            nlp_legal_clarity = self._clamp(100.0 - legal_signal_risk, 0.0, 100.0)
            legal_clarity_score = self._clamp(
                (0.70 * legal_clarity_score) + (0.30 * nlp_legal_clarity),
                0.0,
                100.0,
            )

        transit_distance = float(features.get("distance_to_transit_m", 1500.0))
        cbd_distance = float(features.get("distance_to_cbd_m", 8000.0))
        hospital_distance = float(features.get("distance_to_hospital_m", 2000.0))

        proximity_adjustment = 0.0
        if transit_distance <= 600:
            proximity_adjustment += 4.0
            record_proximity_signal_usage(signal="transit", bucket="favorable")
        elif transit_distance >= 3000:
            proximity_adjustment -= 4.0
            record_proximity_signal_usage(signal="transit", bucket="adverse")
        else:
            record_proximity_signal_usage(signal="transit", bucket="neutral")

        if cbd_distance <= 5000:
            proximity_adjustment += 2.0
            record_proximity_signal_usage(signal="cbd", bucket="favorable")
        elif cbd_distance >= 15000:
            proximity_adjustment -= 2.0
            record_proximity_signal_usage(signal="cbd", bucket="adverse")
        else:
            record_proximity_signal_usage(signal="cbd", bucket="neutral")

        if hospital_distance >= 3000:
            proximity_adjustment -= 2.0
            record_proximity_signal_usage(signal="hospital", bucket="adverse")
        else:
            record_proximity_signal_usage(signal="hospital", bucket="neutral")

        rpi = (
            0.35 * location_score
            + 0.25 * fungibility_score
            + 0.20 * market_absorption_score
            + 0.10 * condition_score
            + 0.10 * legal_clarity_score
        )
        rpi += proximity_adjustment

        tenure_type = str(property_context.get("tenure_type", "") or "")
        lease_years_remaining = property_context.get("lease_years_remaining")
        if tenure_type == "LEASEHOLD":
            if lease_years_remaining is None:
                rpi -= 5.0
            else:
                years = int(lease_years_remaining)
                if years <= 0:
                    rpi -= 45.0
                elif years < 30:
                    rpi -= 20.0
                elif years < 60:
                    rpi -= 8.0

        if legal_status == "DISPUTED":
            rpi = min(rpi, 49.0)
        return self._clamp(rpi, 0.0, 100.0)

    def _classify_rpi(self, rpi_score: float) -> str:
        if rpi_score >= 80:
            return "HIGHLY_LIQUID"
        if rpi_score >= 50:
            return "MODERATE_LIQUIDITY"
        return "ILLIQUID"

    def _compute_discount(
        self,
        *,
        rpi_score: float,
        features: dict,
        property_context: dict,
        condition_adjustment: dict,
    ) -> tuple[float, float, float]:
        subtype = str(property_context.get("subtype", "APARTMENT"))
        base = self._BASE_DISCOUNT_BY_SUBTYPE.get(
            subtype, self._BASE_DISCOUNT_BY_SUBTYPE["APARTMENT"]
        )

        adjustment = 0.0
        if rpi_score < 50:
            adjustment += 8.0
        elif rpi_score > 80:
            adjustment -= 5.0

        legal_status = str(property_context.get("legal_status_indicator", ""))
        if legal_status == "DISPUTED":
            adjustment += 15.0

        absorption_proxy = float(features.get("absorption_proxy", 0.0))
        if absorption_proxy < 0.30:
            adjustment += 5.0

        age_years = int(property_context.get("age_years", 0) or 0)
        if age_years > 15:
            adjustment += 4.0

        city_tier = int(features.get("city_tier_encoded", 2))
        if city_tier == 1:
            adjustment -= 3.0

        transit_distance = float(features.get("distance_to_transit_m", 1500.0))
        cdb_distance = float(features.get("distance_to_cbd_m", 8000.0))
        if transit_distance >= 3000:
            adjustment += 2.0
        elif transit_distance <= 600:
            adjustment -= 1.5

        if cdb_distance >= 15000:
            adjustment += 1.0
        elif cdb_distance <= 5000:
            adjustment -= 1.0

        if bool(condition_adjustment.get("applied", False)):
            score = float(condition_adjustment.get("score", 50.0))
            confidence = float(condition_adjustment.get("confidence", 0.0))
            if score < 40.0:
                adjustment += ((40.0 - score) / 40.0) * 4.0 * confidence
            elif score > 70.0:
                adjustment -= ((score - 70.0) / 30.0) * 2.0 * confidence

        tenure_type = str(property_context.get("tenure_type", "") or "")
        lease_years_remaining = property_context.get("lease_years_remaining")
        if tenure_type == "LEASEHOLD":
            if lease_years_remaining is None:
                adjustment += 3.0
            else:
                years = int(lease_years_remaining)
                if years <= 0:
                    adjustment += 35.0
                elif years < 30:
                    adjustment += 12.0
                elif years < 60:
                    adjustment += 4.0

        discount_min = self._clamp(base.min_pct + adjustment, 5.0, 80.0)
        discount_max = self._clamp(base.max_pct + adjustment, discount_min, 85.0)
        discount_applied = (discount_min + discount_max) / 2
        return discount_min, discount_max, discount_applied

    def _estimate_ttl(
        self,
        *,
        rpi_score: float,
        features: dict,
        property_context: dict,
        condition_adjustment: dict,
    ) -> tuple[int, int]:
        if rpi_score >= 80:
            lower, upper = 20, 45
        elif rpi_score >= 65:
            lower, upper = 45, 75
        elif rpi_score >= 50:
            lower, upper = 75, 120
        elif rpi_score >= 35:
            lower, upper = 120, 180
        else:
            lower, upper = 180, 240

        absorption_proxy = float(features.get("absorption_proxy", 0.0))
        if absorption_proxy < 0.30:
            upper = int(round(upper * 1.30))

        legal_status = str(property_context.get("legal_status_indicator", ""))
        if legal_status == "DISPUTED":
            lower = int(round(lower * 2.0))

        subtype = str(property_context.get("subtype", "APARTMENT"))
        city_tier = int(features.get("city_tier_encoded", 2))
        if subtype == "PLOT" and city_tier != 1:
            lower += 20
            upper += 20

        listing_density_score = float(features.get("listing_density_score", 0.0))
        if listing_density_score >= 0.75:
            lower += 15
            upper += 15

        transit_distance = float(features.get("distance_to_transit_m", 1500.0))
        cdb_distance = float(features.get("distance_to_cbd_m", 8000.0))
        if transit_distance <= 600:
            lower = max(10, lower - 10)
            upper = max(lower, upper - 15)
        elif transit_distance >= 3000:
            lower += 10
            upper += 15

        if cdb_distance >= 15000:
            lower += 8
            upper += 12

        if bool(condition_adjustment.get("applied", False)):
            score = float(condition_adjustment.get("score", 50.0))
            confidence = float(condition_adjustment.get("confidence", 0.0))
            if score < 40.0:
                lower += int(round(((40.0 - score) / 40.0) * 10.0 * confidence))
                upper += int(round(((40.0 - score) / 40.0) * 20.0 * confidence))
            elif score > 70.0:
                ttl_reduction = int(round(((score - 70.0) / 30.0) * 10.0 * confidence))
                lower = max(10, lower - ttl_reduction)
                upper = max(lower, upper - ttl_reduction)

        tenure_type = str(property_context.get("tenure_type", "") or "")
        lease_years_remaining = property_context.get("lease_years_remaining")
        if tenure_type == "LEASEHOLD":
            if lease_years_remaining is None:
                lower += 10
                upper += 20
            else:
                years = int(lease_years_remaining)
                if years <= 0:
                    lower += 90
                    upper += 120
                elif years < 30:
                    lower += 30
                    upper += 60
                elif years < 60:
                    lower += 12
                    upper += 24

        if lower > upper:
            upper = lower
        return lower, upper

    def _build_risk_flags(
        self,
        *,
        fraud_flags: list[dict],
        confidence_score: float,
        legal_status: str,
        absorption_proxy: float,
        sparse_data: bool,
        condition_score: float,
        condition_confidence: float,
        condition_source: str,
        legal_signal_risk: float,
        legal_signal_confidence: float,
        legal_signal_source: str,
        legal_signal_degraded: bool,
        age_years: int,
        tenure_type: str,
        lease_years_remaining: int | None,
        property_context: dict,
        features: dict,
    ) -> list[dict]:
        flags: list[dict] = list(fraud_flags)

        existing_codes = {str(flag.get("flag_code", "")) for flag in flags}
        if (
            confidence_score < get_settings().prediction_confidence_threshold
            and "CONFIDENCE_BELOW_THRESHOLD" not in existing_codes
        ):
            flags.append(
                {
                    "flag_code": "CONFIDENCE_BELOW_THRESHOLD",
                    "severity": "HIGH",
                    "description": "Prediction interval spread indicates lower confidence.",
                }
            )
        if legal_status == "DISPUTED" and "DISPUTED_LEGAL_STATUS" not in existing_codes:
            flags.append(
                {
                    "flag_code": "DISPUTED_LEGAL_STATUS",
                    "severity": "CRITICAL",
                    "description": "Legal status is disputed and materially impacts liquidity.",
                }
            )
        if absorption_proxy < 0.30 and "LOW_MARKET_ABSORPTION" not in existing_codes:
            flags.append(
                {
                    "flag_code": "LOW_MARKET_ABSORPTION",
                    "severity": "HIGH",
                    "description": "Low absorption proxy indicates slower expected liquidation.",
                }
            )
        if sparse_data and "SPARSE_COMPARABLE_DATA" not in existing_codes:
            flags.append(
                {
                    "flag_code": "SPARSE_COMPARABLE_DATA",
                    "severity": "MEDIUM",
                    "description": "Sparse comparable data may increase valuation uncertainty.",
                }
            )
        if (
            condition_source == "image"
            and condition_confidence < 0.35
            and "IMAGE_CONDITION_LOW_CONFIDENCE" not in existing_codes
        ):
            flags.append(
                {
                    "flag_code": "IMAGE_CONDITION_LOW_CONFIDENCE",
                    "severity": "MEDIUM",
                    "description": (
                        "Image condition signal is low-confidence and used in "
                        "degraded mode."
                    ),
                }
            )

        if (
            legal_signal_source == "nlp"
            and legal_signal_confidence < 0.35
            and "LEGAL_NLP_LOW_CONFIDENCE" not in existing_codes
        ):
            flags.append(
                {
                    "flag_code": "LEGAL_NLP_LOW_CONFIDENCE",
                    "severity": "MEDIUM",
                    "description": (
                        "Legal NLP signal is low-confidence and used in degraded mode."
                    ),
                }
            )

        if (
            legal_signal_source == "nlp"
            and legal_signal_confidence >= 0.60
            and legal_signal_risk >= 75.0
            and legal_status != "DISPUTED"
            and "LEGAL_NLP_RISK_MISMATCH" not in existing_codes
        ):
            flags.append(
                {
                    "flag_code": "LEGAL_NLP_RISK_MISMATCH",
                    "severity": "HIGH",
                    "description": (
                        "Legal NLP signal indicates elevated legal risk relative to "
                        "declared legal status."
                    ),
                }
            )

        if (
            legal_signal_source == "nlp"
            and legal_signal_degraded
            and "LEGAL_NLP_DEGRADED" not in existing_codes
        ):
            flags.append(
                {
                    "flag_code": "LEGAL_NLP_DEGRADED",
                    "severity": "LOW",
                    "description": "Legal NLP enrichment is currently degraded.",
                }
            )
        if (
            condition_source == "image"
            and condition_confidence >= 0.60
            and age_years >= 20
            and condition_score >= 80.0
            and "IMAGE_CONDITION_SIGNAL_CONFLICT" not in existing_codes
        ):
            flags.append(
                {
                    "flag_code": "IMAGE_CONDITION_SIGNAL_CONFLICT",
                    "severity": "MEDIUM",
                    "description": (
                        "Image condition signal conflicts with age-based "
                        "depreciation profile."
                    ),
                }
            )

        transit_distance = float(features.get("distance_to_transit_m", 1500.0))
        hospital_distance = float(features.get("distance_to_hospital_m", 2000.0))
        if transit_distance >= 3000 and "TRANSIT_ACCESS_DEFICIT" not in existing_codes:
            flags.append(
                {
                    "flag_code": "TRANSIT_ACCESS_DEFICIT",
                    "severity": "MEDIUM",
                    "description": (
                        "Poor transit proximity may reduce buyer demand and "
                        "resale speed."
                    ),
                }
            )
        if hospital_distance >= 3000 and "HEALTHCARE_ACCESS_DEFICIT" not in existing_codes:
            flags.append(
                {
                    "flag_code": "HEALTHCARE_ACCESS_DEFICIT",
                    "severity": "LOW",
                    "description": (
                        "Limited hospital proximity may moderately affect "
                        "marketability."
                    ),
                }
            )

        if tenure_type == "LEASEHOLD":
            if lease_years_remaining is not None and int(lease_years_remaining) <= 0:
                if "LEASEHOLD_EXPIRED_OR_UNMORTGAGEABLE" not in existing_codes:
                    flags.append(
                        {
                            "flag_code": "LEASEHOLD_EXPIRED_OR_UNMORTGAGEABLE",
                            "severity": "CRITICAL",
                            "description": (
                                "Lease tenure is expired or effectively unmortgageable."
                            ),
                        }
                    )
            elif lease_years_remaining is None or int(lease_years_remaining) < 30:
                if "LEASEHOLD_SHORT_TENURE" not in existing_codes:
                    flags.append(
                        {
                            "flag_code": "LEASEHOLD_SHORT_TENURE",
                            "severity": "HIGH",
                            "description": (
                                "Lease tenure below 30 years materially impacts liquidity."
                            ),
                        }
                    )

        property_type = str(property_context.get("property_type", "RESIDENTIAL"))
        if (
            property_type == "COMMERCIAL"
            and property_context.get("monthly_rent_inr") in (None, 0, 0.0)
            and "COMMERCIAL_INCOME_SIGNAL_MISSING" not in existing_codes
        ):
            flags.append(
                {
                    "flag_code": "COMMERCIAL_INCOME_SIGNAL_MISSING",
                    "severity": "MEDIUM",
                    "description": (
                        "Commercial income signal is missing; valuation relies on comparables/cost."
                    ),
                }
            )
        return flags

    def _clamp(self, value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))
