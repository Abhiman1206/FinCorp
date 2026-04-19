import asyncio
import json

import fincorp_engine.clients.geocoding as geocoding_module
from fincorp_engine.clients.geocoding import NEGATIVE_CACHE_SENTINEL, geocoding_client
from fincorp_engine.settings import get_settings


def _run(coro):
    return asyncio.run(coro)


def test_geocoding_cache_hit_returns_cached_payload(monkeypatch) -> None:
    cached_payload = {"lat": 18.52, "lng": 73.85, "city": "Pune", "state": "Maharashtra"}

    async def fake_get(_: str):
        return json.dumps(cached_payload)

    async def fake_set(*args, **kwargs):
        raise AssertionError("cache set should not be called on cache hit")

    monkeypatch.setattr(geocoding_module.redis_client, "get", fake_get)
    monkeypatch.setattr(geocoding_module.redis_client, "set", fake_set)

    result = _run(geocoding_client.geocode_address("Koregaon Park, Pune"))

    assert result == cached_payload


def test_geocoding_negative_cache_is_written_on_full_lookup_miss(monkeypatch) -> None:
    set_calls: list[dict] = []

    async def fake_get(_: str):
        return None

    async def fake_set(key: str, value: str, ttl_seconds: int | None = None):
        set_calls.append({"key": key, "value": value, "ttl_seconds": ttl_seconds})
        return True

    monkeypatch.setattr(geocoding_module.redis_client, "get", fake_get)
    monkeypatch.setattr(geocoding_module.redis_client, "set", fake_set)
    monkeypatch.setattr(
        geocoding_client,
        "_google_geocode",
        lambda address: None,
    )
    monkeypatch.setattr(
        geocoding_client,
        "_nominatim_geocode",
        lambda address: None,
    )

    result = _run(geocoding_client.geocode_address("Unknown Place 123"))

    assert result is None
    assert len(set_calls) == 1
    assert set_calls[0]["value"] == NEGATIVE_CACHE_SENTINEL
    assert set_calls[0]["ttl_seconds"] == get_settings().geocoding_negative_cache_ttl_seconds
