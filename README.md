# FinCorp Engine

AI-powered collateral valuation and resale liquidity engine for secured lending (LAP-style underwriting).

FinCorp estimates two lender-critical outcomes from a single property payload:
1. What is the collateral worth now?
2. How liquid is the collateral under recovery scenarios?

The platform is API-first, explainable, and designed to plug into LOS and risk decisioning workflows.

## What This Solution Delivers

- Market value range in INR (lower, median, upper)
- Distress value range with dynamic liquidity discounts
- Resale Potential Index (RPI) with liquidity classification
- Estimated time-to-liquidate (TTL) range in days
- Risk flags with severity taxonomy
- Explainability drivers (SHAP-backed + deterministic context drivers)
- Asynchronous batch valuation with progress tracking

## Why This Is Not A Black Box

Core decision paths are explicit and auditable:

- Deterministic formulas for confidence score, RPI, TTL, and discounting
- Rule-based guardrails (circle-rate floor, distress constraints, confidence thresholds)
- Feature lineage and fraud-check artifacts generated in analysis stage
- Structured risk taxonomy and narrative collateral summary in reporting stage
- Request-level traceability through request_id and optional audit persistence

## Tech Stack

- Language: Python 3.11+
- API: FastAPI
- Data and ORM: PostgreSQL/PostGIS, SQLAlchemy, Alembic
- Cache and queue: Redis, Celery
- Explainability: shap
- Observability: Prometheus metrics, OpenTelemetry hooks
- Frontend: React + Vite (separate app under frontend)

## Repository Layout

```text
src/fincorp_engine/
  api/              HTTP routes, request schemas, auth/rate-limit
  orchestrator/     Stage-based request execution and error mapping
  modules/
    analysis/       Feature construction and fraud checks
    prediction/     Valuation, RPI, discount and TTL logic
    reporting/      Explainability payload and risk taxonomy
    batch/          Async batch job orchestration and status store
  workers/          Celery tasks
  repositories/     Reference data access
  observability/    Metrics and tracing instrumentation
tests/              API, module, and orchestrator tests
docs/               PRDs, architecture docs, and delivery plans
data/reference/     Seed snapshots for circle rates, POI, listings
frontend/           UI for valuation and operations screens
```

## System Flow

1. Ingestion:
   - Validate payload
   - Geocode or reverse-geocode location
   - Optional leasehold inference from legal text
   - Optional image condition enrichment
   - Optional legal NLP enrichment
2. Analysis:
   - Circle rate lookup
   - POI distance and IPI scoring
   - Listing density, absorption, and market proxies
   - Fraud and sparse-data checks
3. Prediction:
   - Quantile valuation band (with circle-rate floor)
   - Confidence score derivation
   - RPI, liquidity discounts, and TTL estimation
   - Commercial blending (income/comparable/cost when applicable)
4. Reporting:
   - SHAP driver payload
   - Risk taxonomy normalization
   - Human-readable collateral summary
5. Output:
   - Contracted JSON response with model metadata and timings

## API Surface

### v1 Core Valuation

- POST /v1/collateral/valuate
- GET /v1/collateral/valuate/{request_id}

### v2 Batch Valuation

- POST /v2/collateral/valuate/batch
- GET /v2/collateral/valuate/batch/{batch_id}

Batch limits:
- 1 to 500 properties per request
- Async execution via Celery
- Status includes state, counters, progress_pct, and per-item result payloads

### Health Endpoints

- GET /health/live
- GET /health/ready
- GET /health/db
- GET /health/cache

## Request Model (High-Level)

Required:
- address or coordinates
- property_type
- property_subtype
- carpet_area_sqft
- age_years

Optional (examples):
- monthly_rent_inr
- legal_status_indicator
- legal_context_text
- tenure_type and lease_years_remaining
- images (max 10)
- floor and lift signals

## Response Model (High-Level)

- market_value_range
- distress_value_range
- resale_potential_index
- rpi_classification
- estimated_time_to_liquidate_days
- confidence_score
- requires_manual_review
- key_value_drivers
- risk_flags
- collateral_summary
- model_metadata

## Local Development

### Prerequisites

- Python 3.11+
- Docker + Docker Compose
- Git

### 1. Environment Setup

```bash
python -m venv .venv
.venv/Scripts/activate
pip install -e .[dev]
copy .env.example .env
```

### 2. Start Local Infra

```bash
docker compose up -d postgres redis
```

### 3. Database Migration

```bash
alembic upgrade head
```

### 4. Seed Reference Data

```bash
python scripts/seed_circle_rates.py
python scripts/seed_poi.py
python scripts/seed_listing_proxies.py
```

### 5. Start API

```bash
uvicorn fincorp_engine.main:app --reload --app-dir src
```

### 6. Start Batch Worker (separate terminal)

```bash
celery -A fincorp_engine.workers.celery_app.celery_app worker --loglevel=INFO --queues=fincorp_batch
```

## Frontend

The frontend app is under frontend.

```bash
cd frontend
npm install
npm run dev
```

Default local UI URL is http://127.0.0.1:5173.

## Testing and Quality Gates

Run full suite:

```bash
pytest
```

Run lint:

```bash
ruff check .
```

Focused regression slice used during acceptance hardening:

```bash
python -m pytest tests/api/test_valuate.py tests/modules/test_prediction_service.py tests/modules/test_reporting_service.py tests/api/test_batch.py
```

## Observability

Prometheus metrics endpoint:

- GET /metrics

Sample PromQL snippets:

```promql
sum by (outcome) (rate(fincorp_reverse_geocode_enrichment_total[5m]))

100 * (
  sum(rate(fincorp_reverse_geocode_enrichment_total{outcome="hit"}[5m])) /
  clamp_min(sum(rate(fincorp_reverse_geocode_enrichment_total[5m])), 1e-9)
)

sum by (signal, bucket) (rate(fincorp_proximity_signal_usage_total[5m]))
```

## Phase Alignment Snapshot

Implemented and active in code:
- MVP valuation and liquidity engine
- Explainability pipeline
- Commercial valuation blend (rule-based)
- Leasehold signal handling
- Image condition and legal NLP optional enrichments (graceful degradation)
- Batch async API and worker pipeline

Planned or partial relative to advanced PRD2 ambitions:
- Scenario-aware stress impact in prediction outputs
- CERSAI live integration
- Survival-model TTL (currently deterministic bands + adjustments)
- GWR spatial modeling (currently weighted distance heuristics)
- Streaming real-time feed stack (Kafka/Spark/TorchServe/MLflow rollout)

## Security and Runtime Notes

- API key auth is enabled by default (configurable)
- Per-key rate limiting is supported through Redis
- Request payload masking is supported in audit persistence flow
- Coverage bounds are configurable in settings

## Configuration

Primary runtime config comes from .env values prefixed with FINCORP_.

Key variables:
- FINCORP_DATABASE_URL
- FINCORP_SYNC_DATABASE_URL
- FINCORP_REDIS_URL
- FINCORP_REFERENCE_SNAPSHOT_DATE
- FINCORP_PREDICTION_CONFIDENCE_THRESHOLD
- FINCORP_SECURITY_API_KEYS
- FINCORP_SECURITY_RATE_LIMIT_ENABLED

See .env.example for the complete baseline.

## Troubleshooting

1. API returns dependency outage:
   - Check Redis/Postgres health
   - Verify geocoding and optional enrichment dependencies
2. Batch stuck in queued:
   - Confirm Celery worker is running on fincorp_batch queue
3. Sparse-data behavior:
   - Ensure reference data seeds are loaded for target city zones
4. Auth failures:
   - Verify Bearer token matches configured API keys

## License

Internal project. Add explicit license policy before external distribution.
