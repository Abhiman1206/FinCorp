from fastapi.testclient import TestClient

from fincorp_engine.main import app

client = TestClient(app)


def test_metrics_endpoint_exposes_fincorp_metrics() -> None:
    # Trigger at least one application request before scraping metrics.
    live_response = client.get("/health/live")
    assert live_response.status_code == 200

    metrics_response = client.get("/metrics")

    assert metrics_response.status_code == 200
    assert "fincorp_http_requests_total" in metrics_response.text
    assert "fincorp_http_request_latency_seconds" in metrics_response.text
    assert "fincorp_proximity_signal_usage_total" in metrics_response.text
    assert "fincorp_reverse_geocode_enrichment_total" in metrics_response.text
