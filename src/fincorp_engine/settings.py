from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="FINCORP_")

    env: str = "local"
    api_title: str = "FinCorp Valuation API"
    api_version: str = "0.1.0"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://fincorp:fincorp@localhost:5432/fincorp"
    sync_database_url: str = "postgresql+psycopg://fincorp:fincorp@localhost:5432/fincorp"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    redis_url: str = "redis://localhost:6379/0"
    redis_socket_timeout_seconds: float = 2.0
    redis_max_connections: int = 50
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"
    batch_queue_name: str = "fincorp_batch"
    batch_job_status_ttl_seconds: int = 604800
    google_geocoding_api_key: str = ""
    nominatim_base_url: str = "https://nominatim.openstreetmap.org"
    geocoding_timeout_seconds: float = 3.0
    geocoding_cache_ttl_seconds: int = 2_592_000
    geocoding_negative_cache_ttl_seconds: int = 300
    coverage_bounds: list[tuple[float, float, float, float]] = [
        (18.32, 18.72, 73.55, 74.05),
        (19.00, 19.35, 72.70, 73.05),
        (12.80, 13.20, 77.35, 77.80),
        (17.20, 17.60, 78.20, 78.70),
        (28.35, 28.95, 76.80, 77.60),
    ]
    audit_persistence_enabled: bool = False
    reference_snapshot_date: str = "2026-04-17"
    prediction_confidence_threshold: float = 0.50
    prediction_enable_artifact_adapter: bool = False
    prediction_quantile_artifact_path: str = ""
    prediction_fallback_on_adapter_error: bool = True
    prediction_avm_model_version: str = "1.0.0-fallback"
    prediction_rpi_model_version: str = "1.0.0-rules"
    prediction_circle_rate_reference: str = "DLC Reference"

    security_auth_enabled: bool = True
    security_api_keys: str = "test-api-key"
    security_rate_limit_enabled: bool = False
    security_rate_limit_requests: int = 120
    security_rate_limit_window_seconds: int = 60
    security_retrieval_retention_days: int = 90

    orchestrator_ingestion_timeout_seconds: float = 1.0
    orchestrator_geocoding_timeout_seconds: float = 3.0
    orchestrator_analysis_timeout_seconds: float = 4.0
    orchestrator_prediction_timeout_seconds: float = 2.0
    orchestrator_reporting_timeout_seconds: float = 2.0

    orchestrator_external_max_retries: int = 2
    orchestrator_retry_backoff_base_seconds: float = 0.1
    orchestrator_retry_backoff_max_seconds: float = 0.5

    orchestrator_circuit_breaker_failure_threshold: int = 3
    orchestrator_circuit_breaker_recovery_seconds: float = 30.0

    observability_metrics_enabled: bool = True
    observability_tracing_enabled: bool = False
    observability_service_name: str = "fincorp-engine"
    observability_otlp_endpoint: str = ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
