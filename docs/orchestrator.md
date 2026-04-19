# Orchestrator Technical Design
## AI-Powered Collateral Valuation and Resale Liquidity Engine (MVP)

## Purpose

The orchestrator coordinates ingestion, analysis, prediction, and reporting as a single synchronous request pipeline while handling retries, timeout policies, error mapping, and traceability.

## Inputs

- Authenticated HTTP request context
- Request payload from caller
- Service-level configuration:
  - Timeouts
  - Retry rules
  - Circuit breaker thresholds
  - Feature flags

## Outputs

- Final success response or normalized error response
- End-to-end execution trace and timing spans
- Audit event records for each stage transition

## Dependencies

- FastAPI orchestration layer
- Internal module contracts:
  - ingestion
  - analysis
  - prediction
  - reporting
- OpenTelemetry-compatible tracing
- Structured logger
- Metrics collector

## Interfaces

### Inbound Interface

- `POST /v1/collateral/valuate`

### Internal Stage Interfaces

1. `ingestion.validate_and_normalize(request)`
2. `analysis.build_features(normalized_request)`
3. `prediction.compute(feature_vector)`
4. `reporting.assemble(valuation_result, analysis_artifacts)`

### Outbound Interface

- Success payload with `status=SUCCESS`
- Error payload with mapped code and HTTP status

## Orchestration Policy

- Max end-to-end timeout: 5 seconds.
- No retry for deterministic validation errors.
- Controlled retry for transient dependency errors (geocoding/network).
- Circuit break geocoding provider after threshold failures.
- Always attach `request_id` and stage timings in logs.

## Error Mapping

- Ingestion validation failure -> `400`
- Coverage/scope failure -> `422`
- Inference runtime failure -> `500`
- Downstream dependency outage -> `503`

## Non-Functional Notes

- p95 pipeline latency target: <= 3 seconds.
- Concurrency target: >= 50 requests.
- The orchestrator remains stateless to support horizontal scaling.
