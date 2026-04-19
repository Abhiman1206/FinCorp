from __future__ import annotations

import asyncio
from datetime import date

from fincorp_engine.modules.analysis import AnalysisService


class _CircleRate:
    def __init__(self, zone_id: str, rate_psf: float) -> None:
        self.zone_id = zone_id
        self.rate_psf = rate_psf


class _ListingProxy:
    def __init__(
        self,
        zone_id: str,
        listing_density_score: float,
        absorption_proxy: float,
        price_to_asking_ratio: float,
        active_listings_count: int,
    ) -> None:
        self.zone_id = zone_id
        self.listing_density_score = listing_density_score
        self.absorption_proxy = absorption_proxy
        self.price_to_asking_ratio = price_to_asking_ratio
        self.active_listings_count = active_listings_count


class FakeReferenceRepository:
    def __init__(
        self,
        circle_rates: list[_CircleRate],
        listing_proxies: list[_ListingProxy],
        poi_distances: dict[str, float | None],
    ) -> None:
        self._circle_rates = circle_rates
        self._listing_proxies = listing_proxies
        self._poi_distances = poi_distances

    async def list_circle_rates_for_city(
        self,
        city: str,
        property_type: str,
        snapshot_date: date,
    ) -> list[_CircleRate]:
        _ = city, property_type, snapshot_date
        return self._circle_rates

    async def list_listing_proxies_for_city(
        self,
        city: str,
        snapshot_date: date,
    ) -> list[_ListingProxy]:
        _ = city, snapshot_date
        return self._listing_proxies

    async def get_min_poi_distance_meters(
        self,
        lat: float,
        lng: float,
        city: str,
        poi_type: str,
    ) -> float | None:
        _ = lat, lng, city
        return self._poi_distances.get(poi_type)


def _normalized_request() -> dict:
    return {
        "request_id": "test-request",
        "location": {
            "lat": 18.5204,
            "lng": 73.8567,
            "city": "Pune",
            "state": "MH",
            "address_raw": "Shivajinagar",
        },
        "property": {
            "type": "RESIDENTIAL",
            "subtype": "APARTMENT",
            "carpet_area_sqft": 950,
            "age_years": 11,
            "optional": {
                "floor_number": 6,
                "total_floors": 12,
                "has_lift": False,
                "occupancy_status": "VACANT",
                "monthly_rent_inr": None,
                "legal_status_indicator": "CLEAR",
                "rera_registered": None,
                "built_up_area_sqft": 1050,
            },
        },
    }


async def _test_analysis_service_builds_full_feature_vector_and_artifacts() -> None:
    repo = FakeReferenceRepository(
        circle_rates=[_CircleRate("PUN_NORTH_01", 16800), _CircleRate("PUN_EAST_01", 15400)],
        listing_proxies=[
            _ListingProxy(
                "PUN_NORTH_01",
                listing_density_score=0.62,
                absorption_proxy=0.57,
                price_to_asking_ratio=0.96,
                active_listings_count=151,
            )
        ],
        poi_distances={
            "TRANSIT": 450,
            "CBD": None,
            "SCHOOL": None,
            "HOSPITAL": 900,
            "HIGHWAY": None,
            "COMMERCIAL_HUB": None,
        },
    )
    service = AnalysisService(reference_repository=repo, snapshot_date=date(2026, 4, 17))

    result = await service.build_features(_normalized_request())

    assert result["feature_vector"]["request_id"] == "test-request"
    features = result["feature_vector"]["features"]
    assert features["circle_rate_psf"] == 16800
    assert features["listing_density_score"] == 0.62
    assert features["absorption_proxy"] == 0.57
    assert 0 <= features["ipi_score"] <= 100
    assert features["distance_to_transit_m"] == 450.0
    assert features["distance_to_hospital_m"] == 900.0
    assert "distance_to_cbd_m" in features

    checks = result["feature_vector"]["checks"]
    flag_codes = {flag["flag_code"] for flag in checks["fraud_flags"]}
    assert "RERA_REGISTRATION_UNVERIFIED" in flag_codes
    assert "FLOOR_ACCESSIBILITY_CONCERN" in flag_codes

    artifacts = result["analysis_artifacts"]
    assert artifacts["feature_lineage"]
    assert artifacts["data_coverage"]["sparse_data"] is True


async def _test_analysis_service_uses_deterministic_zone_selection_with_activity_tiebreaker(
) -> None:
    repo = FakeReferenceRepository(
        circle_rates=[_CircleRate("ZONE_A", 12000), _CircleRate("ZONE_B", 11900)],
        listing_proxies=[
            _ListingProxy(
                "ZONE_A",
                listing_density_score=0.45,
                absorption_proxy=0.45,
                price_to_asking_ratio=0.95,
                active_listings_count=40,
            ),
            _ListingProxy(
                "ZONE_B",
                listing_density_score=0.60,
                absorption_proxy=0.58,
                price_to_asking_ratio=0.97,
                active_listings_count=170,
            ),
        ],
        poi_distances={},
    )
    service = AnalysisService(reference_repository=repo, snapshot_date=date(2026, 4, 17))

    result = await service.build_features(_normalized_request())

    lineage = result["analysis_artifacts"]["feature_lineage"]
    zone_entries = [entry for entry in lineage if entry["feature_name"] == "circle_rate_psf"]
    assert zone_entries
    assert zone_entries[0]["zone_id"] == "ZONE_B"


def test_analysis_service_builds_full_feature_vector_and_artifacts_sync() -> None:
    asyncio.run(_test_analysis_service_builds_full_feature_vector_and_artifacts())


def test_analysis_service_uses_deterministic_zone_selection_with_activity_tiebreaker_sync() -> None:
    asyncio.run(_test_analysis_service_uses_deterministic_zone_selection_with_activity_tiebreaker())


async def _test_acceptance_ipi_coverage_all_amenity_types_present() -> None:
    repo = FakeReferenceRepository(
        circle_rates=[_CircleRate("PUN_NORTH_01", 16800)],
        listing_proxies=[
            _ListingProxy(
                "PUN_NORTH_01",
                listing_density_score=0.62,
                absorption_proxy=0.57,
                price_to_asking_ratio=0.96,
                active_listings_count=151,
            )
        ],
        poi_distances={
            "TRANSIT": 400,
            "CBD": 2500,
            "SCHOOL": 700,
            "HOSPITAL": 900,
            "HIGHWAY": 1200,
            "COMMERCIAL_HUB": 800,
        },
    )
    service = AnalysisService(reference_repository=repo, snapshot_date=date(2026, 4, 17))

    result = await service.build_features(_normalized_request())

    lineage = result["analysis_artifacts"]["feature_lineage"]
    ipi_lineage = next(item for item in lineage if item["feature_name"] == "ipi_score")
    amenity_names = {item["amenity"] for item in ipi_lineage["components"]}
    assert amenity_names == {
        "TRANSIT",
        "CBD",
        "SCHOOL",
        "HOSPITAL",
        "HIGHWAY",
        "COMMERCIAL_HUB",
    }


async def _test_acceptance_metro_distance_monotonic_value_direction() -> None:
    close_repo = FakeReferenceRepository(
        circle_rates=[_CircleRate("PUN_NORTH_01", 16800)],
        listing_proxies=[
            _ListingProxy(
                "PUN_NORTH_01",
                listing_density_score=0.62,
                absorption_proxy=0.57,
                price_to_asking_ratio=0.96,
                active_listings_count=151,
            )
        ],
        poi_distances={
            "TRANSIT": 300,
            "CBD": 2500,
            "SCHOOL": 700,
            "HOSPITAL": 900,
            "HIGHWAY": 1200,
            "COMMERCIAL_HUB": 800,
        },
    )
    far_repo = FakeReferenceRepository(
        circle_rates=[_CircleRate("PUN_NORTH_01", 16800)],
        listing_proxies=[
            _ListingProxy(
                "PUN_NORTH_01",
                listing_density_score=0.62,
                absorption_proxy=0.57,
                price_to_asking_ratio=0.96,
                active_listings_count=151,
            )
        ],
        poi_distances={
            "TRANSIT": 3200,
            "CBD": 2500,
            "SCHOOL": 700,
            "HOSPITAL": 900,
            "HIGHWAY": 1200,
            "COMMERCIAL_HUB": 800,
        },
    )

    close_service = AnalysisService(
        reference_repository=close_repo,
        snapshot_date=date(2026, 4, 17),
    )
    far_service = AnalysisService(
        reference_repository=far_repo,
        snapshot_date=date(2026, 4, 17),
    )

    close_result = await close_service.build_features(_normalized_request())
    far_result = await far_service.build_features(_normalized_request())

    close_ipi = close_result["feature_vector"]["features"]["ipi_score"]
    far_ipi = far_result["feature_vector"]["features"]["ipi_score"]
    assert far_ipi <= close_ipi


async def _test_acceptance_market_proxy_non_null_coverage_threshold() -> None:
    repo = FakeReferenceRepository(
        circle_rates=[_CircleRate("PUN_NORTH_01", 16800)],
        listing_proxies=[
            _ListingProxy(
                "PUN_NORTH_01",
                listing_density_score=0.62,
                absorption_proxy=0.57,
                price_to_asking_ratio=0.96,
                active_listings_count=151,
            )
        ],
        poi_distances={
            "TRANSIT": 400,
            "CBD": 2500,
            "SCHOOL": 700,
            "HOSPITAL": 900,
            "HIGHWAY": 1200,
            "COMMERCIAL_HUB": 800,
        },
    )
    service = AnalysisService(reference_repository=repo, snapshot_date=date(2026, 4, 17))

    non_null_count = 0
    total = 20
    for _ in range(total):
        result = await service.build_features(_normalized_request())
        features = result["feature_vector"]["features"]
        if (
            features["listing_density_score"] is not None
            and features["absorption_proxy"] is not None
        ):
            non_null_count += 1

    coverage = non_null_count / total
    assert coverage >= 0.85


def test_acceptance_ipi_coverage_all_amenity_types_present_sync() -> None:
    asyncio.run(_test_acceptance_ipi_coverage_all_amenity_types_present())


def test_acceptance_metro_distance_monotonic_value_direction_sync() -> None:
    asyncio.run(_test_acceptance_metro_distance_monotonic_value_direction())


def test_acceptance_market_proxy_non_null_coverage_threshold_sync() -> None:
    asyncio.run(_test_acceptance_market_proxy_non_null_coverage_threshold())
