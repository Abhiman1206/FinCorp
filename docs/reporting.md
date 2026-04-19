# Reporting Technical Design
## AI-Powered Collateral Valuation and Resale Liquidity Engine (MVP)

## Purpose

The reporting module assembles explainable, audit-ready API responses by combining prediction outputs with feature-level evidence and risk narratives.

## Inputs

- `valuation_result` from prediction module
- `analysis_artifacts` from analysis module
- SHAP contributions from explainability pipeline
- Risk taxonomy definitions

## Outputs

- Final API response payload
- Structured collateral summary (with narrative)
- Driver explanations and risk flags
- Persisted response record for 90-day retrieval

## Dependencies

- SHAP library
- Risk flag taxonomy registry
- Template-based summary generator
- Persistent store for response archival

## Interfaces

### Inbound Interface

Internal data contracts:

- `valuation_result`
- `shap_driver_payload`
- `feature_vector` (for risk taxonomy enrichment)
- `property_context`

### Outbound Interface (external)

- HTTP response body for `POST /v1/collateral/valuate`
- Retrieval endpoint payload for `GET /v1/collateral/valuate/{request_id}`

### Output Schema (summary)

```json
{
  "request_id": "uuid-v4",
  "status": "SUCCESS",
  "market_value_range": {},
  "distress_value_range": {},
  "resale_potential_index": 0,
  "estimated_time_to_liquidate_days": {},
  "confidence_score": 0,
  "requires_manual_review": false,
  "key_value_drivers": [],
  "risk_flags": [],
  "collateral_summary": {
    "classification": "MODERATE_LIQUIDITY",
    "confidence_score": 0,
    "review_recommendation": "STRAIGHT_THROUGH_REVIEW",
    "risk_flag_count": 0,
    "narrative": "string"
  },
  "model_metadata": {}
}
```

## Processing Rules

- Return top 5 SHAP drivers by absolute impact.
- Enforce impact sign consistency:
  - POSITIVE -> INR impact > 0
  - NEGATIVE -> INR impact < 0
- Emit only taxonomy-compliant flag codes.
- Include severity for each risk flag.
- Generate summary narrative in <= 3 sentences.
- Include model metadata in every successful response.

## Non-Functional Notes

- Target reporting latency: <= 400 ms at p95.
- Response assembly must be deterministic for same inputs and model version.
