# FinCorp Engine

MVP service for AI-powered collateral valuation and resale liquidity scoring.

## Quick Start

1. Create and activate a Python 3.11+ virtual environment.
2. Install dependencies:
   - `pip install -e .[dev]`
3. Start local infra (PostGIS + Redis):
   - `docker compose up -d`
4. Run DB migrations:
   - `alembic upgrade head`
5. Seed reference data snapshots:
   - `python scripts/seed_circle_rates.py`
   - `python scripts/seed_poi.py`
   - `python scripts/seed_listing_proxies.py`
6. Run the API:
   - `uvicorn fincorp_engine.main:app --reload --app-dir src`
7. Run the Celery batch worker (separate terminal):
   - `celery -A fincorp_engine.workers.celery_app.celery_app worker --loglevel=INFO --queues=fincorp_batch`
7. Run tests:
   - `pytest`

## Batch Valuation API (v2)

- Enqueue batch: `POST /v2/collateral/valuate/batch`
- Track progress: `GET /v2/collateral/valuate/batch/{batch_id}`

Batch jobs are executed asynchronously through Celery and Redis. Status payload includes:

- `state` (`QUEUED`, `RUNNING`, `COMPLETED`)
- `processed_count`, `success_count`, `failed_count`
- `progress_pct`
- item-level `results`

## Health Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /health/db`
- `GET /health/cache`

## Metrics Dashboard Snippet (PromQL)

Use these queries in Grafana (or any Prometheus-compatible dashboard) for the new Track-3 counters.

```promql
# 1) Reverse-geocode enrichment outcomes (requests/min by outcome)
sum by (outcome) (
   rate(fincorp_reverse_geocode_enrichment_total[5m])
)

# 2) Reverse-geocode enrichment hit rate (%)
100 * (
   sum(rate(fincorp_reverse_geocode_enrichment_total{outcome="hit"}[5m]))
   /
   clamp_min(sum(rate(fincorp_reverse_geocode_enrichment_total[5m])), 1e-9)
)

# 3) Proximity signal usage (events/min by signal and bucket)
sum by (signal, bucket) (
   rate(fincorp_proximity_signal_usage_total[5m])
)

# 4) Proximity adverse share (%) per signal
100 * (
   sum by (signal) (rate(fincorp_proximity_signal_usage_total{bucket="adverse"}[5m]))
   /
   clamp_min(sum by (signal) (rate(fincorp_proximity_signal_usage_total[5m])), 1e-9)
)
```

## Phase 10 Validation Runbook

Execute these gates before release sign-off:

1. Run acceptance and regression suite:
   - `pytest`
2. Run lint gate:
   - `ruff check .`
3. Verify Phase 10 acceptance tests in the suite cover:
   - PRD 15.1 valuation logic constraints (floor, age directionality, IPI monotonicity, synthetic MAPE harness)
   - PRD 15.2 liquidity constraints (DISPUTED RPI threshold, TTL-RPI inverse behavior, distress-market invariant, competition TTL impact)
   - PRD 15.3 feature depth checks (IPI amenity coverage, market proxy coverage, legal signal propagation)
   - PRD 15.4 deployability checks (mandatory-only payload resilience, error mapping coverage)
   - PRD 15.5 explainability checks (driver coverage, sign consistency, collateral summary, taxonomy membership)

Release candidate can proceed only when all gates pass and Phase 9 performance evidence is attached.
