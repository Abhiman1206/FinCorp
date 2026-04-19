# Build Order
## AI-Powered Collateral Valuation and Resale Liquidity Engine (MVP)

Version: 1.0  
Last Updated: 2026-04-17

---

## Goal

Deliver a production-ready MVP in the safest implementation sequence, minimizing rework and dependency risk.

---

## Build Sequence

### Phase 1: Project Foundation

Build:
- Repository structure and package layout
- Environment config, dependency management, linting, tests bootstrap
- Basic FastAPI app with health endpoints

Depends on:
- None

Done when:
- App starts locally
- Health endpoints return 200
- Test framework runs

---

### Phase 2: Data and Infrastructure Primitives

Build:
- PostgreSQL plus PostGIS setup
- Redis cache setup
- Base schema for circle rates, POI, listing proxies, audit records
- Seed pipelines for reference data snapshots

Depends on:
- Phase 1

Done when:
- DB migrations apply successfully
- Reference tables can be queried
- Redis read/write works

---

### Phase 3: Ingestion Module

Build:
- Request schema validation
- Address or coordinate handling
- Geocoding adapter with cache
- Error normalization for invalid payloads and geocoding failures
- PII-safe request logging with request_id

Depends on:
- Phases 1 and 2

Done when:
- Invalid input returns expected 400 and 422 codes
- Valid payload produces normalized request object
- request_id is present for success and failure paths

---

### Phase 4: Analysis Module

Build:
- Circle rate lookup by geospatial zone
- IPI computation using POI distances
- Neighborhood quality scoring from land-use data
- Market activity proxies from cached listing snapshots
- Fraud and sanity checks

Depends on:
- Phases 2 and 3

Done when:
- Feature vector is generated for valid requests
- Fraud checks emit structured precursors
- Feature lineage is recorded

---

### Phase 5: Prediction Module

Build:
- AVM quantile inference pipeline
- Confidence score derivation
- RPI deterministic weighted scorer
- Liquidity discount calculator
- Distress value and TTL estimators
- Floor and sanity constraints

Depends on:
- Phase 4

Done when:
- Market value range always respects circle-rate floor
- Distress outputs and TTL outputs are generated
- Confidence and manual-review flags are consistent

---

### Phase 6: Reporting Module

Build:
- Response assembler
- SHAP top-driver extraction
- Risk flag taxonomy mapping and severity assignment
- Collateral summary generation
- Model metadata attachment

Depends on:
- Phases 4 and 5

Done when:
- Output matches response contract
- Driver sign and impact consistency checks pass
- Risk flags only use approved taxonomy values

---

### Phase 7: Orchestrator and End-to-End Flow

Build:
- Synchronous orchestration across ingestion, analysis, prediction, reporting
- Stage timeouts, retries, and circuit breaker policy
- Error mapping across module boundaries

Depends on:
- Phases 3 to 6

Done when:
- End-to-end request path returns full valuation response
- Failure modes map to expected HTTP status and error code
- request_id and stage timings appear in logs

---

### Phase 8: Security and Governance Controls

Build:
- API key auth and per-key rate limiting
- TLS and secret management controls
- 90-day retrieval endpoint by request_id
- Model version and data snapshot metadata governance

Depends on:
- Phases 1, 2, and 7

Done when:
- Unauthorized requests are blocked
- Retrieval endpoint returns historical responses
- Model metadata appears on all success responses

---

### Phase 9: Performance and Reliability Hardening

Build:
- Caching optimization for geocoding and feature reuse
- Query indexing and hot-path optimization
- Metrics, tracing, and alerting
- Load testing and latency tuning

Depends on:
- Phases 2 and 7

Done when:
- p95 latency is 3 seconds or better
- Concurrency target of 50 or more is sustained
- SLO dashboards and alerts are active

---

### Phase 10: Validation and Release Readiness

Build:
- Acceptance tests from PRD sections 15.1 to 15.5
- Contract and regression test suite
- Deployment checklist and release candidate sign-off

Depends on:
- Phases 1 to 9

Done when:
- All acceptance criteria pass
- No release-blocking defects remain
- MVP is approved for LOS integration

---

## Parallel Work Opportunities

Can run in parallel after Phase 2:
- Ingestion implementation and observability baseline
- Reporting templates and risk taxonomy registry

Can run in parallel after Phase 4:
- AVM quantile model integration
- RPI and liquidity rule implementation

Can run in parallel after Phase 7:
- Security hardening
- Performance hardening

---

## Critical Path

Phase 1 -> Phase 2 -> Phase 3 -> Phase 4 -> Phase 5 -> Phase 6 -> Phase 7 -> Phase 10

Notes:
- Phases 8 and 9 should start as soon as Phase 7 is stable, then converge into Phase 10.

---

## Recommended Milestone Cut

Milestone A: Core pipeline ready
- Complete phases 1 to 7

Milestone B: Production readiness
- Complete phases 8 and 9

Milestone C: Launch readiness
- Complete phase 10
