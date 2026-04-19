# Ingestion Technical Design
## AI-Powered Collateral Valuation and Resale Liquidity Engine (MVP)

## Purpose

The ingestion module receives collateral valuation requests, validates payloads, resolves geolocation, and emits a normalized request object for downstream analysis.

## Inputs

- API request body (JSON) from LOS caller
- API key metadata (tenant, rate limits)
- One of:
  - `address` (string)
  - `coordinates.lat` and `coordinates.lng` (float)
- Mandatory fields:
  - `property_type`
  - `property_subtype`
  - `carpet_area_sqft`
  - `age_years`
- Optional fields:
  - `floor_number`, `total_floors`, `has_lift`
  - `occupancy_status`, `monthly_rent_inr`
  - `legal_status_indicator`, `rera_registered`
  - `built_up_area_sqft`, `caller_reference_id`

## Outputs

- `normalized_request` object for analysis module
- Geocoded coordinates when address is provided
- Validation error response when payload fails checks
- Correlation metadata:
  - `request_id`
  - `received_at`
  - `tenant_id`

## Dependencies

- FastAPI request validation (Pydantic models)
- API gateway authentication and rate limiting
- Geocoding providers:
  - Primary: Google Geocoding API
  - Fallback: Nominatim
- Redis for geocoding cache
- Structured logging sink for audit trail

## Interfaces

### Inbound Interface

- `POST /v1/collateral/valuate`
- `Content-Type: application/json`
- `Authorization: Bearer <api_key>`

### Outbound Interface (to analysis module)

`normalized_request` schema:

```json
{
  "request_id": "uuid-v4",
  "tenant_id": "string",
  "location": {
    "lat": 18.5204,
    "lng": 73.8567,
    "address_raw": "string",
    "city": "string",
    "state": "string"
  },
  "property": {
    "type": "RESIDENTIAL",
    "subtype": "APARTMENT",
    "carpet_area_sqft": 950,
    "age_years": 11,
    "optional": {}
  },
  "validation": {
    "is_valid": true,
    "warnings": []
  }
}
```

### Error Interface

- `400 MISSING_MANDATORY_FIELD`
- `400 INVALID_FIELD_VALUE`
- `400 GEOCODING_FAILED`
- `422 LOCATION_OUTSIDE_COVERAGE`
- `503 SERVICE_UNAVAILABLE`

## Processing Rules

- Reject request if both address and coordinates are absent.
- Prefer coordinates when both address and coordinates are present.
- Mask PII in logs before persistence.
- Populate `request_id` for every request path (success and failure).

## Non-Functional Notes

- Target ingestion latency: <= 600 ms at p95.
- Cache geocoding hits for repeated address requests.
