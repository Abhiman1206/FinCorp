from __future__ import annotations

from time import perf_counter

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import Counter, Histogram

from fincorp_engine.settings import get_settings

HTTP_REQUESTS_TOTAL = Counter(
    "fincorp_http_requests_total",
    "Total HTTP requests served by the API.",
    ["method", "route", "status_code"],
)

HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "fincorp_http_request_latency_seconds",
    "HTTP request latency in seconds.",
    ["method", "route"],
    buckets=(0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0),
)

ORCHESTRATOR_STAGE_LATENCY_MS = Histogram(
    "fincorp_orchestrator_stage_latency_milliseconds",
    "Orchestrator stage latency in milliseconds.",
    ["stage", "outcome"],
    buckets=(10, 25, 50, 100, 250, 500, 1000, 2000, 4000, 8000),
)

GEOCODING_REQUESTS_TOTAL = Counter(
    "fincorp_geocoding_requests_total",
    "Geocoding provider request outcomes.",
    ["provider", "outcome"],
)

GEOCODING_LATENCY_SECONDS = Histogram(
    "fincorp_geocoding_latency_seconds",
    "Geocoding provider latency in seconds.",
    ["provider"],
    buckets=(0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 3.0, 5.0),
)

GEOCODING_CACHE_EVENTS_TOTAL = Counter(
    "fincorp_geocoding_cache_events_total",
    "Geocoding cache events and outcomes.",
    ["event"],
)

REVERSE_GEOCODE_ENRICHMENT_TOTAL = Counter(
    "fincorp_reverse_geocode_enrichment_total",
    "Reverse-geocode enrichment outcomes for coordinate-based ingestion.",
    ["outcome"],
)

PROXIMITY_SIGNAL_USAGE_TOTAL = Counter(
    "fincorp_proximity_signal_usage_total",
    "Proximity signal usage buckets during prediction scoring.",
    ["signal", "bucket"],
)

_TRACING_INITIALIZED = False


def monotonic_seconds() -> float:
    return perf_counter()


def setup_tracing() -> None:
    global _TRACING_INITIALIZED

    if _TRACING_INITIALIZED:
        return

    settings = get_settings()
    if not settings.observability_tracing_enabled:
        return

    resource = Resource.create({"service.name": settings.observability_service_name})
    provider = TracerProvider(resource=resource)

    if settings.observability_otlp_endpoint:
        exporter = OTLPSpanExporter(endpoint=settings.observability_otlp_endpoint)
        processor = BatchSpanProcessor(exporter)
        provider.add_span_processor(processor)

    trace.set_tracer_provider(provider)
    _TRACING_INITIALIZED = True


def get_tracer(name: str):
    return trace.get_tracer(name)


def record_http_request(
    *,
    method: str,
    route: str,
    status_code: int,
    elapsed_seconds: float,
) -> None:
    status = str(status_code)
    HTTP_REQUESTS_TOTAL.labels(method=method, route=route, status_code=status).inc()
    HTTP_REQUEST_LATENCY_SECONDS.labels(method=method, route=route).observe(elapsed_seconds)


def record_orchestrator_stage(*, stage: str, outcome: str, elapsed_ms: int) -> None:
    ORCHESTRATOR_STAGE_LATENCY_MS.labels(stage=stage, outcome=outcome).observe(float(elapsed_ms))


def record_geocoding_call(*, provider: str, outcome: str, elapsed_seconds: float) -> None:
    GEOCODING_REQUESTS_TOTAL.labels(provider=provider, outcome=outcome).inc()
    GEOCODING_LATENCY_SECONDS.labels(provider=provider).observe(elapsed_seconds)


def record_geocoding_cache(*, event: str) -> None:
    GEOCODING_CACHE_EVENTS_TOTAL.labels(event=event).inc()


def record_reverse_geocode_enrichment(*, outcome: str) -> None:
    REVERSE_GEOCODE_ENRICHMENT_TOTAL.labels(outcome=outcome).inc()


def record_proximity_signal_usage(*, signal: str, bucket: str) -> None:
    PROXIMITY_SIGNAL_USAGE_TOTAL.labels(signal=signal, bucket=bucket).inc()
