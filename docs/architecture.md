# Architecture Technical Design
## AI-Powered Collateral Valuation and Resale Liquidity Engine (MVP)

Version: 1.0  
Status: Draft  
Last Updated: April 2026  
Source: Aligned to docs/PRD.md

---

## 1. Purpose

This document translates the PRD into an implementable system architecture for the MVP. It defines:

- System boundaries and major components
- Data flow from request ingestion to explainable output
- Model serving and feature computation design
- Security, observability, performance, and governance controls
- Deployment topology and scaling approach

The architecture is intentionally optimized for MVP constraints: fast time to market, auditability, explainability, and low operational complexity.

## Inputs

- Collateral valuation request payload from LOS
- API key identity and rate-limit context
- External location input (`address` or `coordinates`)
- Reference data snapshots:
  - Circle rates
  - POI and land-use data
  - Listing market proxies
  - RERA compliance snapshots

## Outputs

- End-user API response with valuation, liquidity, explainability, and risk flags
- Persisted 90-day audit/retrieval record keyed by `request_id`
- Operational telemetry:
  - traces
  - metrics
  - structured logs

## Dependencies

- FastAPI service runtime
- API gateway (auth, throttling, routing)
- PostgreSQL + PostGIS
- Redis cache
- Geocoding providers (Google/Nominatim)
- Model runtime stack (XGBoost/CatBoost + SHAP)

## Interfaces

### External Interfaces

- `POST /v1/collateral/valuate`
- `GET /v1/collateral/valuate/{request_id}`
- `GET /health/live`
- `GET /health/ready`

### Internal Interfaces

- Ingestion module contract
- Analysis module contract
- Prediction module contract
- Reporting module contract

---

## 2. Architectural Drivers

### 2.1 Business Drivers

- Replace manual and subjective collateral appraisals with consistent, data-led valuation.
- Quantify resale liquidity (not only intrinsic value) for underwriting and recovery planning.
- Integrate directly into LOS with synchronous API response.

### 2.2 Technical Drivers

- p95 API latency <= 3 seconds.
- Deterministic, auditable valuation floor (circle rate enforcement).
- Explainable output (key drivers, risk flags, confidence, model metadata).
- Stateless API service, easy horizontal scaling.

### 2.3 Constraints

- MVP data sources are mixed quality and partially batch-refreshed.
- Coverage limited to selected Indian cities and residential subtypes.
- Full legal NLP, image models, and advanced survival modeling are deferred.

---

## 3. Scope and Boundaries

### 3.1 In Scope (MVP)

- Synchronous REST valuation endpoint
- Residential collateral valuation and liquidity estimation
- Circle rate anchored market value range
- Distress sale value range and time-to-liquidate range
- RPI scoring and rule-based risk flags
- SHAP-based value driver explainability

### 3.2 Out of Scope (MVP)

- Computer vision condition scoring
- Title document NLP parsing
- Commercial/industrial deep coverage
- Real-time transaction feed ingestion
- Survival analysis models for liquidity duration

---

## 4. High-Level Architecture

```text
[LOS / Underwriting Caller]
          |
          | HTTPS POST /v1/collateral/valuate
          v
[API Gateway + Auth + Rate Limit]
          |
          v
[Valuation API Service (FastAPI)]
  |-- Input validation
  |-- PII masking + request logging
  |-- Orchestration
  |
  |--> [Geocoding Adapter]
  |--> [Feature Engineering Service]
  |       |-- Circle rate lookup
  |       |-- IPI + neighborhood score
  |       |-- Market activity proxy lookup
  |       |-- Fraud/sanity checks
  |
  |--> [Model Inference Service]
  |       |-- AVM quantile prediction (p10/p50/p90)
  |       |-- RPI deterministic scoring
  |       |-- Liquidity discount + TTL estimation
  |
  |--> [Explainability Service]
  |       |-- SHAP top drivers
  |       |-- Risk flag assembly
  |       |-- Collateral summary generation
  |
  v
[Response Assembler + Model Metadata]
          |
          v
[JSON Response]
```

Design principle: keep business logic in one deployable API service for MVP, but isolate domains as modules to allow clean extraction into microservices in later phases.

---

## 5. Component Architecture

## 5.1 API Gateway Layer

Responsibilities:

- API key authentication
- Per-key throttling and quota policy
- Request size limits and basic WAF rules
- Request ID injection and trace propagation

Preferred implementation:

- Cloud-managed API gateway (or Nginx/Traefik for self-managed MVP)

## 5.2 Valuation API Service (FastAPI)

Responsibilities:

- Pydantic schema validation
- Endpoint orchestration
- Error normalization (`400`, `422`, `500`, `503`)
- Canonical endpoint handling

Canonical endpoint:

- `POST /v1/collateral/valuate`

Backward compatibility note:

- If needed, expose `POST /v1/valuate` as an alias for integration ease.

## 5.3 Geocoding Adapter

Responsibilities:

- Resolve address to coordinates
- Normalize location metadata (city, state, locality)
- Return deterministic `GEOCODING_FAILED` on unresolved inputs

Behavior:

- Primary provider: Google Geocoding API
- Fallback provider: Nominatim
- Redis cache for repeated addresses and coordinate lookups

## 5.4 Feature Engineering Service

Responsibilities:

- Build model-ready feature vector
- Execute deterministic checks before inference
- Emit intermediate feature lineage for audit

Submodules:

- Circle Rate Lookup (PostgreSQL/PostGIS)
- Infrastructure Proximity Index (POI distance computation)
- Neighborhood Quality Scoring (land-use derived)
- Market Activity Proxies (listing density, absorption, price-to-asking)
- Fraud Checks (size plausibility, ratio checks, type-location mismatch)

## 5.5 Model Inference Service

Responsibilities:

- AVM quantile prediction (`p10`, `p50`, `p90`)
- Circle rate floor and output sanity constraints
- RPI weighted composite scoring
- Liquidity discount and distress value computation
- TTL range lookup and adjustment logic

Model artifacts:

- Versioned via semantic versioning
- Loaded at startup; hot swap only via controlled deployment

## 5.6 Explainability Service

Responsibilities:

- SHAP contribution extraction for top 5 value drivers
- Directional impact mapping with INR conversion
- Risk flag taxonomy matching and severity assignment
- Plain-language collateral summary synthesis

Output guardrails:

- No unsupported or out-of-taxonomy flag codes
- Positive/negative impact sign consistency

## 5.7 Persistence and Data Layer

Primary stores:

- PostgreSQL + PostGIS
  - Circle rates
  - POI snapshots and land use references
  - Listing proxy aggregates
  - Request/response audit records (PII minimized)
- Redis
  - Geocoding cache
  - Frequent feature cache
  - Short-lived request dedupe (optional)

Retention:

- 90-day request retrieval support (`GET /v1/collateral/valuate/{request_id}`)

---

## 6. Data Flow

## 6.1 Synchronous Request Flow

1. Caller sends JSON payload to API gateway.
2. API gateway authenticates, rate limits, forwards request with trace ID.
3. API validates mandatory fields and enum/range correctness.
4. Address is geocoded if coordinates are not provided.
5. Feature pipeline computes engineered features and fraud checks.
6. Inference layer predicts market value range and liquidity outputs.
7. Explainability layer computes SHAP drivers and risk flags.
8. Response assembler attaches summary and model metadata.
9. Response returned to caller.
10. Masked request/response persisted for audit and replay.

## 6.2 Failure Handling

- Validation failure -> `400`
- Unsupported scope/coverage -> `422`
- Geocoding unresolved -> `400`
- Internal model failure -> `500`
- Dependency outage (geocoder/db) -> `503`

---

## 7. Deployment Architecture

## 7.1 Runtime Topology (MVP)

```text
[Client/LOS]
   |
[API Gateway]
   |
[Valuation API Pods x N]
   |        | \
   |        |  \-> [Redis]
   |        \----> [PostgreSQL + PostGIS]
   |
   \-> [External Geocoding API]
```

Deployment mode:

- Containerized services via Docker
- Single region to minimize complexity in MVP
- Horizontal scaling on API pods

## 7.2 Scaling Strategy

- Scale API pods on CPU + request latency thresholds
- Use Redis caching to reduce geocoding and feature recomputation cost
- Batch refresh heavy reference data off the request path

---

## 8. Security Architecture

Authentication and access control:

- API key based auth with scoped permissions per lender
- Optional IP allow-listing for enterprise clients

Data protection:

- TLS 1.2+
- PII masking in logs (address and coordinates)
- Secret management via environment vault (not plain env files in prod)

Abuse protection:

- Rate limiting per key
- Payload size and schema hardening
- Input sanitization and enum whitelisting

---

## 9. Observability and Operations

## 9.1 Logging

- Structured JSON logs with request_id, caller_reference_id, model versions
- Separate audit stream for decision traceability

## 9.2 Metrics

Core operational metrics:

- Latency (`p50`, `p95`, `p99`)
- Throughput and error rate
- Cache hit rates
- Geocoding dependency latency/failures

Core model metrics:

- Confidence score distribution
- Risk flag frequency distribution
- Manual review trigger rate
- Data sparsity rate

## 9.3 Tracing

- End-to-end distributed trace from gateway to DB/geocoder/model modules
- Request-level timing breakdown for SLO debugging

---

## 10. Model Governance Architecture

Model lifecycle controls:

- Versioned artifacts: AVM and RPI model versions included in every response
- Dataset snapshot date captured in metadata
- Controlled release gates for model updates

Change control policy:

- If benchmark delta > 5% on validation set, require credit risk sign-off
- Maintain model changelog linked to release tags

Auditability:

- Every response tied to immutable request_id
- Reconstructable feature and model context for disputes

---

## 11. Performance Design

Latency budget (target p95 <= 3s):

- Gateway + auth: <= 200 ms
- Validation + preprocessing: <= 300 ms
- Geocoding (cached preferred): <= 600 ms
- Feature engineering + lookups: <= 700 ms
- Inference + explainability: <= 900 ms
- Assembly + I/O overhead: <= 300 ms

Optimization priorities:

- Cache geocoding aggressively
- Keep reference datasets indexed and local
- Avoid synchronous external calls beyond geocoding in request path
- Precompute heavy locality aggregates via batch jobs

---

## 12. Trade-Off Decisions (MVP)

## 12.1 Monolith-First Service vs Microservices

Decision: Modular monolith (single deployable API).

Rationale:

- Faster MVP delivery and simpler operations.
- Easier to debug cross-stage valuation logic initially.

Trade-off accepted:

- Tighter runtime coupling across modules.

Future trigger:

- Split into services when sustained load or team parallelism demands it.

## 12.2 Deterministic RPI vs Learned Liquidity Model

Decision: Deterministic weighted composite RPI.

Rationale:

- Full transparency and immediate auditability.
- Lower data dependence for MVP.

Trade-off accepted:

- Potentially lower predictive power than advanced survival models.

Future trigger:

- Move to survival models once historical liquidation outcomes are available.

## 12.3 Batch Data Refresh vs Real-Time Feeds

Decision: Weekly batch for listing proxies and static reference stores.

Rationale:

- Reduces integration complexity and runtime dependency risk.

Trade-off accepted:

- Market freshness lag.

Future trigger:

- Introduce streaming or daily updates in high-volatility markets.

---

## 13. Reliability and Disaster Recovery

Reliability measures:

- Health checks and readiness probes on API pods
- Circuit breaker and fallback for geocoding dependency
- Graceful degraded-mode output when non-critical features are sparse

Backup and recovery:

- Daily PostgreSQL backup with point-in-time recovery
- Redis considered ephemeral cache (no hard dependency on persistence)

RTO/RPO targets for MVP:

- RTO: <= 4 hours
- RPO: <= 24 hours

---

## 14. Implementation Blueprint

Phase 1 (Core Delivery):

- API contract, validation, geocoding, circle rate lookup
- AVM quantile inference and distress value calculation
- Basic RPI and TTL logic

Phase 2 (Risk and Explainability Hardening):

- Full risk taxonomy implementation
- SHAP pipeline and narrative summary
- 90-day retrieval endpoint and audit enrichment

Phase 3 (Operational Hardening):

- Performance tuning to p95 targets
- SLO dashboards and alerting
- Controlled model release workflow

---

## 15. Open Architecture Items

- Confirm whether `/v1/valuate` alias is needed for existing LOS connectors.
- Finalize city coverage list to size circle rate and POI preload datasets.
- Decide exact fallback behavior when geocoding fails but caller provides partial locality metadata.
- Define lender-specific rate limits and key lifecycle rotation policy.

---

## 16. Appendix A: Key Interfaces

Primary endpoint:

- `POST /v1/collateral/valuate`

Retrieval endpoint:

- `GET /v1/collateral/valuate/{request_id}`

Health endpoints:

- `GET /health/live`
- `GET /health/ready`

---

## 17. Appendix B: Glossary

- AVM: Automated Valuation Model
- RPI: Resale Potential Index
- TTL: Time to Liquidate
- IPI: Infrastructure Proximity Index
- LOS: Loan Origination System
- SRO: Sub-Registrar Office
- SHAP: SHapley Additive exPlanations
