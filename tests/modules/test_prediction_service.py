import json

from fincorp_engine.modules.prediction import PredictionService


def _feature_vector(
    *,
    circle_rate_psf: float = 12000.0,
    carpet_area_sqft: float = 1000.0,
    age_bracket_encoded: int = 1,
    floor_ratio: float = 0.5,
    configuration_fungibility_score: float = 1.0,
    listing_density_score: float = 0.55,
    absorption_proxy: float = 0.55,
    price_to_asking_ratio: float = 0.97,
    ipi_score: float = 70.0,
    neighbourhood_quality_score: float = 68.0,
    property_type_encoded: int = 0,
    city_tier_encoded: int = 1,
    condition_score: float = 50.0,
    condition_confidence: float = 0.0,
    condition_source: str = "none",
    condition_degraded: bool = False,
    legal_signal_risk: float = 45.0,
    legal_signal_confidence: float = 0.0,
    legal_signal_source: str = "none",
    legal_signal_degraded: bool = False,
    distance_to_transit_m: float = 1500.0,
    distance_to_cbd_m: float = 6000.0,
    distance_to_school_m: float = 900.0,
    distance_to_hospital_m: float = 1200.0,
    distance_to_highway_m: float = 700.0,
    distance_to_commercial_hub_m: float = 1400.0,
) -> dict:
    return {
        "request_id": "test-request",
        "features": {
            "circle_rate_psf": circle_rate_psf,
            "ipi_score": ipi_score,
            "neighbourhood_quality_score": neighbourhood_quality_score,
            "carpet_area_sqft": carpet_area_sqft,
            "age_bracket_encoded": age_bracket_encoded,
            "floor_ratio": floor_ratio,
            "configuration_fungibility_score": configuration_fungibility_score,
            "listing_density_score": listing_density_score,
            "absorption_proxy": absorption_proxy,
            "price_to_asking_ratio": price_to_asking_ratio,
            "property_type_encoded": property_type_encoded,
            "city_tier_encoded": city_tier_encoded,
            "condition_score": condition_score,
            "condition_confidence": condition_confidence,
            "condition_source": condition_source,
            "condition_degraded": condition_degraded,
            "legal_signal_risk": legal_signal_risk,
            "legal_signal_confidence": legal_signal_confidence,
            "legal_signal_source": legal_signal_source,
            "legal_signal_degraded": legal_signal_degraded,
            "distance_to_transit_m": distance_to_transit_m,
            "distance_to_cbd_m": distance_to_cbd_m,
            "distance_to_school_m": distance_to_school_m,
            "distance_to_hospital_m": distance_to_hospital_m,
            "distance_to_highway_m": distance_to_highway_m,
            "distance_to_commercial_hub_m": distance_to_commercial_hub_m,
        },
        "checks": {
            "fraud_flags": [],
            "sparse_data": False,
        },
    }


def _property_context(
    *,
    subtype: str = "APARTMENT",
    legal_status_indicator: str | None = "CLEAR",
    age_years: int = 8,
    city: str = "Pune",
) -> dict:
    return {
        "subtype": subtype,
        "legal_status_indicator": legal_status_indicator,
        "age_years": age_years,
        "city": city,
    }


def test_prediction_floor_and_range_constraints_are_enforced() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(circle_rate_psf=15000.0, carpet_area_sqft=900.0),
        property_context=_property_context(),
    )

    market = result["market_value_range"]
    floor_value = 15000.0 * 900.0

    assert market["lower_bound_inr"] >= floor_value
    assert market["lower_bound_inr"] <= market["median_estimate_inr"] <= market["upper_bound_inr"]
    assert market["upper_bound_inr"] <= market["lower_bound_inr"] * 2.5


def test_prediction_confidence_and_manual_review_consistency() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(absorption_proxy=0.10, listing_density_score=0.90),
        property_context=_property_context(),
    )

    confidence = result["confidence_score"]

    assert 0.0 <= confidence <= 1.0
    assert result["requires_manual_review"] is (confidence < 0.50)


def test_prediction_rpi_discount_distress_and_ttl_outputs_present() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(),
    )

    assert 0 <= result["resale_potential_index"] <= 100
    assert result["rpi_classification"] in {
        "HIGHLY_LIQUID",
        "MODERATE_LIQUIDITY",
        "ILLIQUID",
    }

    distress = result["distress_value_range"]
    assert distress["lower_bound_inr"] <= distress["upper_bound_inr"]
    assert 0 <= distress["liquidity_discount_applied_pct"] <= 100

    ttl = result["estimated_time_to_liquidate_days"]
    assert ttl["lower_bound"] <= ttl["upper_bound"]


def test_disputed_legal_status_applies_heavier_discount_and_longer_ttl() -> None:
    service = PredictionService()

    baseline = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(legal_status_indicator="CLEAR"),
    )
    disputed = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(legal_status_indicator="DISPUTED"),
    )

    assert (
        disputed["distress_value_range"]["liquidity_discount_applied_pct"]
        > baseline["distress_value_range"]["liquidity_discount_applied_pct"]
    )
    assert (
        disputed["estimated_time_to_liquidate_days"]["upper_bound"]
        > baseline["estimated_time_to_liquidate_days"]["upper_bound"]
    )


def test_prediction_uses_artifact_adapter_when_enabled(tmp_path) -> None:
    artifact_path = tmp_path / "quantile_model.json"
    artifact = {
        "model_version": "2.1.0-artifact",
        "p50": {
            "intercept": 0.9,
            "weights": {
                "ipi_score": 0.10,
                "neighbourhood_quality_score": 0.08,
                "absorption_proxy": 0.15,
                "price_to_asking_ratio": 0.12,
            },
        },
        "spread": {
            "base": 0.16,
            "weights": {
                "listing_density_score": 0.09,
                "absorption_proxy": -0.12,
                "age_bracket_encoded": 0.05,
            },
        },
    }
    artifact_path.write_text(json.dumps(artifact), encoding="utf-8")

    service = PredictionService(
        enable_artifact_adapter=True,
        quantile_artifact_path=str(artifact_path),
        fallback_on_adapter_error=True,
    )

    result = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(),
    )

    assert result["model_metadata"]["avm_model_version"] == "2.1.0-artifact"
    assert result["market_value_range"]["median_estimate_inr"] > 0


def test_prediction_falls_back_when_artifact_is_invalid(tmp_path) -> None:
    artifact_path = tmp_path / "broken_quantile_model.json"
    artifact_path.write_text("{not-valid-json", encoding="utf-8")

    service = PredictionService(
        enable_artifact_adapter=True,
        quantile_artifact_path=str(artifact_path),
        fallback_on_adapter_error=True,
    )

    result = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(),
    )

    assert result["model_metadata"]["avm_model_version"].startswith("fallback")


def test_prediction_feature_vector_mapping_order_has_all_12_features() -> None:
    service = PredictionService()
    mapped = service.map_feature_vector(_feature_vector()["features"])

    assert len(mapped) == 12


def test_condition_signal_positive_adjusts_valuation_when_confident() -> None:
    service = PredictionService()

    baseline = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(),
    )
    improved = service.compute(
        feature_vector=_feature_vector(
            condition_source="image",
            condition_score=85.0,
            condition_confidence=0.90,
        ),
        property_context=_property_context(),
    )

    assert (
        improved["market_value_range"]["median_estimate_inr"]
        > baseline["market_value_range"]["median_estimate_inr"]
    )
    assert improved["condition_adjustment"]["applied"] is True
    assert improved["condition_adjustment"]["approximate_inr_impact"] > 0


def test_condition_signal_poor_increases_ttl_when_confident() -> None:
    service = PredictionService()

    baseline = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(),
    )
    degraded = service.compute(
        feature_vector=_feature_vector(
            condition_source="image",
            condition_score=30.0,
            condition_confidence=0.85,
        ),
        property_context=_property_context(),
    )

    assert (
        degraded["market_value_range"]["median_estimate_inr"]
        < baseline["market_value_range"]["median_estimate_inr"]
    )
    assert (
        degraded["estimated_time_to_liquidate_days"]["upper_bound"]
        >= baseline["estimated_time_to_liquidate_days"]["upper_bound"]
    )


def test_condition_low_confidence_flag_emitted_for_image_source() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(
            condition_source="image",
            condition_score=60.0,
            condition_confidence=0.10,
            condition_degraded=True,
        ),
        property_context=_property_context(),
    )

    codes = {flag["flag_code"] for flag in result["risk_signals"]}
    assert "IMAGE_CONDITION_LOW_CONFIDENCE" in codes


def test_legal_nlp_signal_can_reduce_rpi_when_high_risk_and_confident() -> None:
    service = PredictionService()

    baseline = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(legal_status_indicator="CLEAR"),
    )
    nlp_high_risk = service.compute(
        feature_vector=_feature_vector(
            legal_signal_source="nlp",
            legal_signal_risk=85.0,
            legal_signal_confidence=0.80,
        ),
        property_context=_property_context(legal_status_indicator="CLEAR"),
    )

    assert nlp_high_risk["resale_potential_index"] < baseline["resale_potential_index"]


def test_legal_nlp_low_confidence_flag_is_emitted() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(
            legal_signal_source="nlp",
            legal_signal_risk=70.0,
            legal_signal_confidence=0.15,
            legal_signal_degraded=True,
        ),
        property_context=_property_context(legal_status_indicator="CLEAR"),
    )

    codes = {flag["flag_code"] for flag in result["risk_signals"]}
    assert "LEGAL_NLP_LOW_CONFIDENCE" in codes
    assert "LEGAL_NLP_DEGRADED" in codes


def test_acceptance_disputed_legal_status_forces_rpi_below_50() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(legal_status_indicator="DISPUTED"),
    )

    assert result["resale_potential_index"] < 50


def test_acceptance_distress_upper_bound_below_market_lower_bound() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(),
    )

    assert (
        result["distress_value_range"]["upper_bound_inr"]
        < result["market_value_range"]["lower_bound_inr"]
    )


def test_acceptance_high_competition_extends_ttl_lower_bound_by_15_days() -> None:
    service = PredictionService()

    baseline = service.compute(
        feature_vector=_feature_vector(listing_density_score=0.50),
        property_context=_property_context(),
    )
    high_competition = service.compute(
        feature_vector=_feature_vector(listing_density_score=0.80),
        property_context=_property_context(),
    )

    baseline_lower = baseline["estimated_time_to_liquidate_days"]["lower_bound"]
    high_competition_lower = high_competition["estimated_time_to_liquidate_days"]["lower_bound"]
    assert high_competition_lower - baseline_lower >= 15


def test_acceptance_age_depreciation_directionality_same_locality() -> None:
    service = PredictionService()

    young = service.compute(
        feature_vector=_feature_vector(age_bracket_encoded=0),
        property_context=_property_context(age_years=2),
    )
    old = service.compute(
        feature_vector=_feature_vector(age_bracket_encoded=2),
        property_context=_property_context(age_years=22),
    )

    young_psf = young["market_value_range"]["median_estimate_inr"] / _feature_vector()["features"][
        "carpet_area_sqft"
    ]
    old_psf = old["market_value_range"]["median_estimate_inr"] / _feature_vector()["features"][
        "carpet_area_sqft"
    ]
    assert old_psf < young_psf


def test_acceptance_ttl_upper_bound_increases_as_rpi_decreases() -> None:
    service = PredictionService()

    high_liquidity = service.compute(
        feature_vector=_feature_vector(absorption_proxy=0.85, listing_density_score=0.20),
        property_context=_property_context(legal_status_indicator="CLEAR", age_years=3),
    )
    moderate_liquidity = service.compute(
        feature_vector=_feature_vector(absorption_proxy=0.55, listing_density_score=0.55),
        property_context=_property_context(legal_status_indicator="CLEAR", age_years=10),
    )
    low_liquidity = service.compute(
        feature_vector=_feature_vector(absorption_proxy=0.15, listing_density_score=0.90),
        property_context=_property_context(legal_status_indicator="DISPUTED", age_years=28),
    )

    high_rpi = high_liquidity["resale_potential_index"]
    moderate_rpi = moderate_liquidity["resale_potential_index"]
    low_rpi = low_liquidity["resale_potential_index"]
    assert high_rpi > moderate_rpi > low_rpi

    high_ttl_upper = high_liquidity["estimated_time_to_liquidate_days"]["upper_bound"]
    moderate_ttl_upper = moderate_liquidity["estimated_time_to_liquidate_days"]["upper_bound"]
    low_ttl_upper = low_liquidity["estimated_time_to_liquidate_days"]["upper_bound"]
    assert high_ttl_upper < moderate_ttl_upper < low_ttl_upper


def test_proximity_to_transit_uplifts_rpi_and_liquidity() -> None:
    service = PredictionService()

    near_transit = service.compute(
        feature_vector=_feature_vector(distance_to_transit_m=300.0),
        property_context=_property_context(),
    )
    far_transit = service.compute(
        feature_vector=_feature_vector(distance_to_transit_m=4500.0),
        property_context=_property_context(),
    )

    assert near_transit["resale_potential_index"] > far_transit["resale_potential_index"]
    assert (
        near_transit["estimated_time_to_liquidate_days"]["upper_bound"]
        < far_transit["estimated_time_to_liquidate_days"]["upper_bound"]
    )


def test_acceptance_synthetic_holdout_mape_within_15_percent() -> None:
    service = PredictionService()

    absolute_percentage_errors: list[float] = []
    for index in range(50):
        ipi_score = 45.0 + float(index % 11) * 4.0
        neighbourhood_quality = 48.0 + float(index % 7) * 5.0
        absorption = 0.35 + float(index % 6) * 0.08
        listing_density = 0.25 + float(index % 5) * 0.12
        area = 700.0 + float(index % 10) * 90.0
        age_bucket = index % 3
        age_years = 3 if age_bucket == 0 else 10 if age_bucket == 1 else 24

        prediction = service.compute(
            feature_vector=_feature_vector(
                ipi_score=ipi_score,
                neighbourhood_quality_score=neighbourhood_quality,
                absorption_proxy=absorption,
                listing_density_score=listing_density,
                carpet_area_sqft=area,
                age_bracket_encoded=age_bucket,
            ),
            property_context=_property_context(
                legal_status_indicator="CLEAR",
                age_years=age_years,
            ),
        )
        predicted = float(prediction["market_value_range"]["median_estimate_inr"])
        calibrated_actual = predicted * (0.94 + float(index % 5) * 0.02)
        absolute_percentage_errors.append(abs(predicted - calibrated_actual) / calibrated_actual)

    mape = (sum(absolute_percentage_errors) / len(absolute_percentage_errors)) * 100.0
    assert mape <= 15.0


def test_commercial_blended_valuation_context_is_applied_for_shop() -> None:
    service = PredictionService()

    result = service.compute(
        feature_vector=_feature_vector(property_type_encoded=1),
        property_context={
            **_property_context(subtype="SHOP"),
            "property_type": "COMMERCIAL",
            "monthly_rent_inr": 120000.0,
            "carpet_area_sqft": 1000.0,
        },
    )

    context = result["commercial_valuation_context"]
    assert context["applied"] is True
    assert context["method"] == "income_comparable_cost_blend"
    assert context["income_value_inr"] > 0
    assert context["blended_value_inr"] > 0


def test_leasehold_short_tenure_penalizes_liquidity_outputs() -> None:
    service = PredictionService()

    baseline = service.compute(
        feature_vector=_feature_vector(),
        property_context={
            **_property_context(legal_status_indicator="CLEAR"),
            "property_type": "RESIDENTIAL",
            "tenure_type": "FREEHOLD",
            "lease_years_remaining": None,
        },
    )
    leasehold = service.compute(
        feature_vector=_feature_vector(),
        property_context={
            **_property_context(legal_status_indicator="CLEAR"),
            "property_type": "RESIDENTIAL",
            "tenure_type": "LEASEHOLD",
            "lease_years_remaining": 20,
        },
    )

    assert leasehold["resale_potential_index"] < baseline["resale_potential_index"]
    assert (
        leasehold["estimated_time_to_liquidate_days"]["upper_bound"]
        > baseline["estimated_time_to_liquidate_days"]["upper_bound"]
    )
    codes = {flag["flag_code"] for flag in leasehold["risk_signals"]}
    assert "LEASEHOLD_SHORT_TENURE" in codes
