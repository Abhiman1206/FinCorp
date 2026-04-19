from fincorp_engine.modules.prediction import PredictionService
from fincorp_engine.modules.reporting import ReportingService


def _feature_vector() -> dict:
    return {
        "request_id": "test-request",
        "features": {
            "circle_rate_psf": 12000.0,
            "ipi_score": 70.0,
            "neighbourhood_quality_score": 68.0,
            "carpet_area_sqft": 1000.0,
            "age_bracket_encoded": 1,
            "floor_ratio": 0.5,
            "configuration_fungibility_score": 1.0,
            "listing_density_score": 0.55,
            "absorption_proxy": 0.55,
            "price_to_asking_ratio": 0.97,
            "property_type_encoded": 0,
            "city_tier_encoded": 1,
            "distance_to_transit_m": 500.0,
            "distance_to_cbd_m": 4500.0,
            "distance_to_school_m": 700.0,
            "distance_to_hospital_m": 1200.0,
            "distance_to_highway_m": 700.0,
            "distance_to_commercial_hub_m": 950.0,
        },
        "checks": {
            "fraud_flags": [
                {
                    "flag_code": "LOW_MARKET_ABSORPTION",
                    "severity": "LOW",
                    "description": "user provided description should be preserved",
                },
                {
                    "flag_code": "UNKNOWN_NON_TAXONOMY_CODE",
                    "severity": "HIGH",
                    "description": "must be filtered",
                },
            ],
            "sparse_data": False,
        },
    }


def _property_context() -> dict:
    return {
        "subtype": "APARTMENT",
        "legal_status_indicator": "CLEAR",
        "age_years": 8,
        "city": "Pune",
    }


def test_reporting_builds_top_5_shap_drivers_with_sign_consistency() -> None:
    prediction_service = PredictionService()
    reporting_service = ReportingService()

    drivers = reporting_service.build_shap_driver_payload(
        prediction_service=prediction_service,
        features=_feature_vector()["features"],
    )

    assert len(drivers) == 5
    for driver in drivers:
        assert driver["direction"] in {"POSITIVE", "NEGATIVE"}
        assert isinstance(driver["approximate_inr_impact"], int)
        if driver["direction"] == "POSITIVE":
            assert driver["approximate_inr_impact"] > 0
        else:
            assert driver["approximate_inr_impact"] < 0


def test_reporting_assembles_structured_summary_and_taxonomy_flags() -> None:
    prediction_service = PredictionService()
    reporting_service = ReportingService()

    valuation_result = prediction_service.compute(
        feature_vector=_feature_vector(),
        property_context=_property_context(),
    )
    drivers = reporting_service.build_shap_driver_payload(
        prediction_service=prediction_service,
        features=_feature_vector()["features"],
    )

    payload = reporting_service.assemble_response(
        request_id="test-request",
        valuation_result=valuation_result,
        feature_vector=_feature_vector(),
        property_context=_property_context(),
        shap_driver_payload=drivers,
    )

    assert payload["status"] == "SUCCESS"
    assert isinstance(payload["collateral_summary"], str)
    summary = payload["collateral_summary"].strip()
    assert summary
    sentence_count = len([part for part in summary.split(".") if part.strip()])
    assert 1 <= sentence_count <= 3
    assert payload["rpi_classification"] in payload["collateral_summary"]

    returned_codes = {flag["flag_code"] for flag in payload["risk_flags"]}
    assert "UNKNOWN_NON_TAXONOMY_CODE" not in returned_codes
    assert "LOW_MARKET_ABSORPTION" in returned_codes


def test_reporting_includes_condition_driver_when_adjustment_applied() -> None:
    prediction_service = PredictionService()
    reporting_service = ReportingService()

    feature_vector = _feature_vector()
    feature_vector["features"].update(
        {
            "condition_source": "image",
            "condition_score": 85.0,
            "condition_confidence": 0.9,
            "condition_degraded": False,
        }
    )

    valuation_result = prediction_service.compute(
        feature_vector=feature_vector,
        property_context=_property_context(),
    )
    drivers = reporting_service.build_shap_driver_payload(
        prediction_service=prediction_service,
        features=feature_vector["features"],
    )

    payload = reporting_service.assemble_response(
        request_id="test-request",
        valuation_result=valuation_result,
        feature_vector=feature_vector,
        property_context=_property_context(),
        shap_driver_payload=drivers,
    )

    assert any(
        driver["driver"] == "image_condition_signal" for driver in payload["key_value_drivers"]
    )
    summary = payload["collateral_summary"].strip()
    sentence_count = len([part for part in summary.split(".") if part.strip()])
    assert 1 <= sentence_count <= 3


def test_reporting_includes_proximity_driver_when_transit_is_near() -> None:
    prediction_service = PredictionService()
    reporting_service = ReportingService()

    feature_vector = _feature_vector()
    valuation_result = prediction_service.compute(
        feature_vector=feature_vector,
        property_context=_property_context(),
    )
    drivers = reporting_service.build_shap_driver_payload(
        prediction_service=prediction_service,
        features=feature_vector["features"],
    )

    payload = reporting_service.assemble_response(
        request_id="test-request",
        valuation_result=valuation_result,
        feature_vector=feature_vector,
        property_context=_property_context(),
        shap_driver_payload=drivers,
    )

    assert any(
        driver["driver"] == "proximity_to_metro_station"
        for driver in payload["key_value_drivers"]
    )


def test_reporting_preserves_leasehold_short_tenure_flag_when_present() -> None:
    reporting_service = ReportingService()

    valuation_result = {
        "market_value_range": {
            "lower_bound_inr": 10000000,
            "median_estimate_inr": 11000000,
            "upper_bound_inr": 12000000,
            "currency": "INR",
        },
        "distress_value_range": {
            "lower_bound_inr": 7000000,
            "upper_bound_inr": 9000000,
            "liquidity_discount_applied_pct": 22.0,
            "currency": "INR",
        },
        "resale_potential_index": 47,
        "rpi_classification": "ILLIQUID",
        "estimated_time_to_liquidate_days": {"lower_bound": 140, "upper_bound": 220},
        "confidence_score": 0.62,
        "requires_manual_review": False,
        "risk_signals": [
            {
                "flag_code": "LEASEHOLD_SHORT_TENURE",
                "severity": "HIGH",
                "description": "Lease tenure below 30 years materially impacts liquidity.",
            }
        ],
        "condition_adjustment": {"applied": False},
        "model_metadata": {
            "avm_model_version": "test",
            "rpi_model_version": "test",
            "data_snapshot_date": "2026-04-17",
            "circle_rate_reference": "test",
        },
    }

    payload = reporting_service.assemble_response(
        request_id="test-request",
        valuation_result=valuation_result,
        feature_vector=_feature_vector(),
        property_context=_property_context(),
        shap_driver_payload=[],
    )

    returned_codes = {flag["flag_code"] for flag in payload["risk_flags"]}
    assert "LEASEHOLD_SHORT_TENURE" in returned_codes
