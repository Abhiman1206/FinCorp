import hashlib
import json
import urllib.parse
import urllib.request
from time import perf_counter

from fincorp_engine.cache.redis_client import redis_client
from fincorp_engine.observability import record_geocoding_cache, record_geocoding_call
from fincorp_engine.settings import get_settings

NEGATIVE_CACHE_SENTINEL = "__NEGATIVE__"


class GeocodingClient:
    async def geocode_address(self, address: str) -> dict[str, float | str] | None:
        normalized = address.strip().lower()
        cache_key = f"geocode:{hashlib.sha256(normalized.encode('utf-8')).hexdigest()}"
        cached = await redis_client.get(cache_key)
        if cached:
            if cached == NEGATIVE_CACHE_SENTINEL:
                record_geocoding_cache(event="negative_hit")
                return None
            record_geocoding_cache(event="hit")
            return json.loads(cached)
        record_geocoding_cache(event="miss")

        result = self._google_geocode(address)
        if result is None:
            result = self._nominatim_geocode(address)

        if result is not None:
            ttl_seconds = get_settings().geocoding_cache_ttl_seconds
            await redis_client.set(cache_key, json.dumps(result), ttl_seconds=ttl_seconds)
            record_geocoding_cache(event="set")
        else:
            ttl_seconds = get_settings().geocoding_negative_cache_ttl_seconds
            await redis_client.set(cache_key, NEGATIVE_CACHE_SENTINEL, ttl_seconds=ttl_seconds)
            record_geocoding_cache(event="negative_set")

        return result

    def _google_geocode(self, address: str) -> dict[str, float | str] | None:
        settings = get_settings()
        if not settings.google_geocoding_api_key:
            return None

        started = perf_counter()
        outcome = "error"

        params = urllib.parse.urlencode(
            {
                "address": address,
                "key": settings.google_geocoding_api_key,
            }
        )
        url = f"https://maps.googleapis.com/maps/api/geocode/json?{params}"

        try:
            with urllib.request.urlopen(
                url,
                timeout=settings.geocoding_timeout_seconds,
            ) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            record_geocoding_call(
                provider="google",
                outcome=outcome,
                elapsed_seconds=perf_counter() - started,
            )
            return None

        if payload.get("status") != "OK":
            record_geocoding_call(
                provider="google",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        first = payload.get("results", [None])[0]
        if not first:
            record_geocoding_call(
                provider="google",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        location = first.get("geometry", {}).get("location", {})
        lat = location.get("lat")
        lng = location.get("lng")
        if lat is None or lng is None:
            record_geocoding_call(
                provider="google",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        city = ""
        state = ""
        for comp in first.get("address_components", []):
            types = comp.get("types", [])
            if "locality" in types:
                city = comp.get("long_name", "")
            if "administrative_area_level_1" in types:
                state = comp.get("long_name", "")

        record_geocoding_call(
            provider="google",
            outcome="success",
            elapsed_seconds=perf_counter() - started,
        )
        return {"lat": float(lat), "lng": float(lng), "city": city, "state": state}

    def _nominatim_geocode(self, address: str) -> dict[str, float | str] | None:
        settings = get_settings()
        started = perf_counter()
        outcome = "error"
        params = urllib.parse.urlencode({"q": address, "format": "json", "limit": 1})
        url = f"{settings.nominatim_base_url}/search?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "fincorp-engine/0.1"})

        try:
            with urllib.request.urlopen(
                req,
                timeout=settings.geocoding_timeout_seconds,
            ) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            record_geocoding_call(
                provider="nominatim",
                outcome=outcome,
                elapsed_seconds=perf_counter() - started,
            )
            return None

        if not payload:
            record_geocoding_call(
                provider="nominatim",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        first = payload[0]
        lat = first.get("lat")
        lng = first.get("lon")
        if lat is None or lng is None:
            record_geocoding_call(
                provider="nominatim",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        record_geocoding_call(
            provider="nominatim",
            outcome="success",
            elapsed_seconds=perf_counter() - started,
        )
        return {
            "lat": float(lat),
            "lng": float(lng),
            "city": "",
            "state": "",
        }

    async def reverse_geocode_coordinates(self, lat: float, lng: float) -> dict[str, str] | None:
        # Keep the request path latency-safe: only use Google reverse geocoding when configured.
        return self._google_reverse_geocode(lat=lat, lng=lng)

    def _google_reverse_geocode(self, *, lat: float, lng: float) -> dict[str, str] | None:
        settings = get_settings()
        if not settings.google_geocoding_api_key:
            return None

        started = perf_counter()
        params = urllib.parse.urlencode(
            {
                "latlng": f"{lat},{lng}",
                "key": settings.google_geocoding_api_key,
            }
        )
        url = f"https://maps.googleapis.com/maps/api/geocode/json?{params}"

        try:
            with urllib.request.urlopen(
                url,
                timeout=settings.geocoding_timeout_seconds,
            ) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            record_geocoding_call(
                provider="google_reverse",
                outcome="error",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        if payload.get("status") != "OK":
            record_geocoding_call(
                provider="google_reverse",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        first = payload.get("results", [None])[0]
        if not first:
            record_geocoding_call(
                provider="google_reverse",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        city = ""
        state = ""
        for comp in first.get("address_components", []):
            types = comp.get("types", [])
            if "locality" in types:
                city = comp.get("long_name", "")
            if "administrative_area_level_1" in types:
                state = comp.get("long_name", "")

        if not city and not state:
            record_geocoding_call(
                provider="google_reverse",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        record_geocoding_call(
            provider="google_reverse",
            outcome="success",
            elapsed_seconds=perf_counter() - started,
        )
        return {
            "city": city,
            "state": state,
        }

    def _nominatim_reverse_geocode(self, *, lat: float, lng: float) -> dict[str, str] | None:
        settings = get_settings()
        started = perf_counter()
        params = urllib.parse.urlencode(
            {
                "lat": lat,
                "lon": lng,
                "format": "json",
                "zoom": 12,
                "addressdetails": 1,
            }
        )
        url = f"{settings.nominatim_base_url}/reverse?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "fincorp-engine/0.1"})

        try:
            with urllib.request.urlopen(
                req,
                timeout=settings.geocoding_timeout_seconds,
            ) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            record_geocoding_call(
                provider="nominatim_reverse",
                outcome="error",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        address = payload.get("address", {})
        city = str(address.get("city") or address.get("town") or address.get("village") or "")
        state = str(address.get("state") or "")
        if not city and not state:
            record_geocoding_call(
                provider="nominatim_reverse",
                outcome="failure",
                elapsed_seconds=perf_counter() - started,
            )
            return None

        record_geocoding_call(
            provider="nominatim_reverse",
            outcome="success",
            elapsed_seconds=perf_counter() - started,
        )
        return {
            "city": city,
            "state": state,
        }

    def is_within_coverage(self, lat: float, lng: float) -> bool:
        for min_lat, max_lat, min_lng, max_lng in get_settings().coverage_bounds:
            if min_lat <= lat <= max_lat and min_lng <= lng <= max_lng:
                return True
        return False


geocoding_client = GeocodingClient()
