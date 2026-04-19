# Prediction Technical Design
## AI-Powered Collateral Valuation and Resale Liquidity Engine (MVP)

## Purpose

The prediction module computes market value range, distress value range, Resale Potential Index (RPI), liquidity discount, and estimated time-to-liquidate.
It produces numeric valuation primitives and model metadata only; explainability and response assembly are owned by the reporting module.

## Inputs

- `feature_vector` from analysis module
- Model artifacts:
  - AVM quantile model (p10, p50, p90)
  - RPI scoring weights
  - Liquidity discount lookup tables
  - TTL lookup and adjustment rules

## Outputs

- `valuation_result`
  - `market_value_range`
  - `distress_value_range`
  - `resale_potential_index`
  - `rpi_classification`
  - `estimated_time_to_liquidate_days`
  - `confidence_score`
  - `requires_manual_review`
- `risk_signals`
  - taxonomy-eligible risk precursors consumed by reporting
- `model_metadata`
  - `avm_model_version`
  - `rpi_model_version`
  - `data_snapshot_date`
  - `circle_rate_reference`

## Dependencies

- XGBoost/CatBoost inference runtime
- Model artifact store (versioned)
- Rule engine for constraints and adjustments
- Numeric libraries for deterministic post-processing

## Interfaces

### Inbound Interface

Internal call from analysis module with engineered features.

### Outbound Interface

`valuation_result` schema:

```json
{
  "market_value_range": {
    "lower_bound_inr": 0,
    "median_estimate_inr": 0,
    "upper_bound_inr": 0,
    "currency": "INR"
  },
  "distress_value_range": {
    "lower_bound_inr": 0,
    "upper_bound_inr": 0,
    "liquidity_discount_applied_pct": 0,
    "currency": "INR"
  },
  "resale_potential_index": 0,
  "rpi_classification": "MODERATE_LIQUIDITY",
  "estimated_time_to_liquidate_days": {
    "lower_bound": 0,
    "upper_bound": 0
  },
  "confidence_score": 0,
  "requires_manual_review": false,
  "risk_signals": [],
  "model_metadata": {}
}
```

### Error Interface

- `500 MODEL_INFERENCE_ERROR`
- `503 SERVICE_UNAVAILABLE`

## Processing Rules

- Compute AVM quantile outputs: p10, p50, p90.
- Enforce value floor:
  - `market_value_lower_bound >= circle_rate * carpet_area_sqft`
- Enforce output sanity cap on range width.
- Compute confidence from quantile spread:
  - `1 - ((upper - lower) / median)`
- Set `requires_manual_review = true` when confidence < 0.50.
- Compute RPI as deterministic weighted composite.
- Apply dynamic liquidity discount adjustments (RPI, legal status, age, absorption, city tier).
- Derive TTL from RPI band with PRD adjustment rules.

## Non-Functional Notes

- Target prediction latency: <= 700 ms at p95.
- Model loading must happen at startup, not per request.
