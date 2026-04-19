# Analysis Technical Design
## AI-Powered Collateral Valuation and Resale Liquidity Engine (MVP)

## Purpose

The analysis module transforms normalized request data into engineered features used by prediction and risk computation.

## Inputs

- `normalized_request` from ingestion module
- Reference datasets:
  - Circle rate tables by SRO zone
  - POI dataset for proximity scoring
  - Land-use classification data
  - Market activity snapshots (listing density, absorption)
  - RERA registry snapshots

## Outputs

- `feature_vector` for prediction module
- `analysis_artifacts` for reporting module
  - Fraud and sanity check outcomes
  - Feature lineage details
  - Coverage and sparsity indicators

## Dependencies

- PostgreSQL + PostGIS for circle rate and geospatial lookups
- Haversine/geospatial distance utilities
- Cached listing aggregates refreshed weekly
- Rule engine for fraud checks
- Redis (optional cache for repeated feature computations)

## Interfaces

### Inbound Interface

Internal call from ingestion module:

```json
{
  "request_id": "uuid-v4",
  "location": {"lat": 0.0, "lng": 0.0},
  "property": {}
}
```

### Outbound Interface (to prediction module)

`feature_vector` schema:

```json
{
  "request_id": "uuid-v4",
  "features": {
    "circle_rate_psf": 0,
    "ipi_score": 0,
    "neighbourhood_quality_score": 0,
    "carpet_area_sqft": 0,
    "age_bracket_encoded": 0,
    "floor_ratio": 0,
    "configuration_fungibility_score": 0,
    "listing_density_score": 0,
    "absorption_proxy": 0,
    "price_to_asking_ratio": 0,
    "property_type_encoded": 0,
    "city_tier_encoded": 0
  },
  "checks": {
    "fraud_flags": [],
    "sparse_data": false
  }
}
```

### Outbound Interface (to reporting module)

- `analysis_artifacts`
  - `feature_lineage`
  - `fraud_check_results`
  - `data_coverage`

## Processing Rules

- Enforce circle-rate mapping by closest SRO zone.
- Compute IPI using weighted amenity bands from PRD.
- Compute neighborhood quality with land-use penalties/bonuses.
- Execute sanity checks:
  - Size plausibility check
  - Built-up to carpet ratio check
  - Location-property mismatch
- Emit structured risk precursors even when non-fatal.

## Non-Functional Notes

- Target analysis latency: <= 900 ms at p95.
- All lookups should be index-backed for stable latency.
