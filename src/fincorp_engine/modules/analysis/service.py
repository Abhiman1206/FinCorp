from __future__ import annotations

from datetime import date

from fincorp_engine.settings import get_settings


class AnalysisService:
    def __init__(self, reference_repository: object, snapshot_date: date | None = None) -> None:
        self._reference_repository = reference_repository
        default_snapshot = date.fromisoformat(get_settings().reference_snapshot_date)
        self._snapshot_date = snapshot_date or default_snapshot

    async def build_features(self, normalized_request: dict) -> dict:
        location = normalized_request.get("location", {})
        property_data = normalized_request.get("property", {})
        optional = property_data.get("optional", {})

        lat = float(location.get("lat", 0.0))
        lng = float(location.get("lng", 0.0))
        city = str(location.get("city", "")).strip()
        property_type = str(property_data.get("type", "RESIDENTIAL"))
        subtype = str(property_data.get("subtype", "APARTMENT"))

        circle_rates = await self._reference_repository.list_circle_rates_for_city(
            city=city,
            property_type=property_type,
            snapshot_date=self._snapshot_date,
        )
        listing_proxies = await self._reference_repository.list_listing_proxies_for_city(
            city=city,
            snapshot_date=self._snapshot_date,
        )

        selected_circle, selected_listing, zone_fallback = self._select_zone(
            circle_rates,
            listing_proxies,
        )

        circle_rate_psf = float(getattr(selected_circle, "rate_psf", 0.0))
        selected_zone_id = getattr(selected_circle, "zone_id", "") if selected_circle else ""

        listing_density_score = 0.50
        absorption_proxy = 0.50
        price_to_asking_ratio = 1.00
        active_listings_count = 0
        sparse_listing_data = True
        if selected_listing is not None:
            listing_density_score = float(selected_listing.listing_density_score)
            absorption_proxy = float(selected_listing.absorption_proxy)
            price_to_asking_ratio = float(selected_listing.price_to_asking_ratio)
            active_listings_count = int(selected_listing.active_listings_count)
            sparse_listing_data = active_listings_count < 5

        ipi_score, ipi_components, missing_ipi_types, distance_features = await self._compute_ipi(
            lat=lat,
            lng=lng,
            city=city,
        )
        sparse_poi_data = bool(missing_ipi_types)

        neighbourhood_quality_score = round(
            self._clamp(
                50
                + ((ipi_score - 50) * 0.30)
                + ((absorption_proxy - 0.50) * 60)
                - (max(0.0, listing_density_score - 0.75) * 40),
                0,
                100,
            ),
            2,
        )

        carpet_area_sqft = float(property_data.get("carpet_area_sqft", 0.0))
        age_years = int(property_data.get("age_years", 0))
        condition_signal = optional.get("condition_signal") or {}
        condition_score = float(condition_signal.get("condition_score", 50.0))
        condition_confidence = float(condition_signal.get("confidence", 0.0))
        condition_source = str(condition_signal.get("source", "none"))
        condition_degraded = bool(condition_signal.get("degraded", False))

        age_bracket_encoded = 0 if age_years < 5 else 1 if age_years <= 15 else 2
        floor_number = optional.get("floor_number")
        total_floors = optional.get("total_floors")
        floor_ratio = 0.0
        if isinstance(floor_number, int) and isinstance(total_floors, int) and total_floors > 0:
            floor_ratio = round(floor_number / total_floors, 4)

        configuration_fungibility_score = {
            "APARTMENT": 1.0,
            "VILLA": 0.70,
            "INDEPENDENT_HOUSE": 0.75,
            "PLOT": 0.60,
            "SHOP": 0.65,
            "WAREHOUSE": 0.55,
        }.get(subtype, 0.60)

        property_type_encoded = {"RESIDENTIAL": 0, "COMMERCIAL": 1, "INDUSTRIAL": 2}.get(
            property_type,
            0,
        )
        tier_1_cities = {"Mumbai", "Pune", "Bengaluru", "Hyderabad", "Delhi NCR"}
        city_tier_encoded = 1 if city in tier_1_cities else 2

        fraud_flags = self._compute_fraud_flags(
            subtype=subtype,
            carpet_area_sqft=carpet_area_sqft,
            built_up_area_sqft=optional.get("built_up_area_sqft"),
            legal_status_indicator=optional.get("legal_status_indicator"),
            rera_registered=optional.get("rera_registered"),
            listing_density_score=listing_density_score,
            absorption_proxy=absorption_proxy,
            age_years=age_years,
            floor_number=floor_number,
            has_lift=optional.get("has_lift"),
            active_listings_count=active_listings_count,
        )

        sparse_data = sparse_poi_data or sparse_listing_data or circle_rate_psf == 0.0

        features = {
            "circle_rate_psf": circle_rate_psf,
            "ipi_score": ipi_score,
            "neighbourhood_quality_score": neighbourhood_quality_score,
            "carpet_area_sqft": carpet_area_sqft,
            "age_bracket_encoded": age_bracket_encoded,
            "floor_ratio": floor_ratio,
            "configuration_fungibility_score": configuration_fungibility_score,
            "listing_density_score": listing_density_score,
            "absorption_proxy": absorption_proxy,
            "price_to_asking_ratio": price_to_asking_ratio,
            "property_type_encoded": property_type_encoded,
            "city_tier_encoded": city_tier_encoded,
            "condition_score": condition_score,
            "condition_confidence": condition_confidence,
            "condition_source": condition_source,
            "condition_degraded": condition_degraded,
            "distance_to_transit_m": distance_features["distance_to_transit_m"],
            "distance_to_cbd_m": distance_features["distance_to_cbd_m"],
            "distance_to_school_m": distance_features["distance_to_school_m"],
            "distance_to_hospital_m": distance_features["distance_to_hospital_m"],
            "distance_to_highway_m": distance_features["distance_to_highway_m"],
            "distance_to_commercial_hub_m": distance_features[
                "distance_to_commercial_hub_m"
            ],
        }
        feature_vector = {
            "request_id": normalized_request.get("request_id"),
            "features": features,
            "checks": {
                "fraud_flags": fraud_flags,
                "sparse_data": sparse_data,
            },
        }

        feature_lineage = [
            {
                "feature_name": "circle_rate_psf",
                "source_table": "circle_rate",
                "snapshot_date": self._snapshot_date.isoformat(),
                "zone_id": selected_zone_id,
                "lookup_method": "city_zone_heuristic",
                "fallback_reason": zone_fallback,
            },
            {
                "feature_name": "ipi_score",
                "source_table": "poi",
                "snapshot_date": self._snapshot_date.isoformat(),
                "lookup_method": "postgis_distance",
                "components": ipi_components,
            },
            {
                "feature_name": "listing_density_score",
                "source_table": "listing_proxy",
                "snapshot_date": self._snapshot_date.isoformat(),
                "zone_id": selected_zone_id,
                "lookup_method": "zone_or_city_fallback",
                "fallback_reason": "missing_listing" if selected_listing is None else "none",
            },
            {
                "feature_name": "condition_score",
                "source_table": "vision_signal",
                "snapshot_date": self._snapshot_date.isoformat(),
                "lookup_method": "image_signal_or_default",
                "components": {
                    "source": condition_source,
                    "confidence": condition_confidence,
                    "degraded": condition_degraded,
                },
            },
        ]

        analysis_artifacts = {
            "feature_vector": feature_vector,
            "feature_lineage": feature_lineage,
            "fraud_check_results": fraud_flags,
            "data_coverage": {
                "sparse_data": sparse_data,
                "missing_poi_types": missing_ipi_types,
                "sparse_listing_data": sparse_listing_data,
                "selected_zone_id": selected_zone_id,
            },
        }

        return {
            "feature_vector": feature_vector,
            "analysis_artifacts": analysis_artifacts,
        }

    def _select_zone(
        self,
        circle_rates: list,
        listing_proxies: list,
    ) -> tuple[object | None, object | None, str]:
        if not circle_rates:
            return None, None, "missing_circle_rate"

        listing_by_zone = {proxy.zone_id: proxy for proxy in listing_proxies}
        candidates_with_listing = [
            (rate, listing_by_zone[rate.zone_id])
            for rate in circle_rates
            if rate.zone_id in listing_by_zone
        ]
        if candidates_with_listing:
            selected_rate, selected_listing = max(
                candidates_with_listing,
                key=lambda item: (
                    int(item[1].active_listings_count),
                    float(item[0].rate_psf),
                    str(item[0].zone_id),
                ),
            )
            return selected_rate, selected_listing, "none"

        selected_rate = max(
            circle_rates,
            key=lambda item: (float(item.rate_psf), str(item.zone_id)),
        )
        return selected_rate, None, "listing_proxy_unavailable"

    async def _compute_ipi(
        self,
        lat: float,
        lng: float,
        city: str,
    ) -> tuple[float, list[dict], list[str], dict[str, float]]:
        amenity_specs: list[tuple[str, str, float]] = [
            ("TRANSIT", "TRANSIT", 0.30),
            ("CBD", "CBD", 0.20),
            ("SCHOOL", "SCHOOL", 0.10),
            ("HOSPITAL", "HOSPITAL", 0.10),
            ("HIGHWAY", "HIGHWAY", 0.15),
            ("COMMERCIAL_HUB", "COMMERCIAL_HUB", 0.15),
        ]

        components: list[dict] = []
        missing: list[str] = []
        distances: dict[str, float] = {
            "distance_to_transit_m": 3000.0,
            "distance_to_cbd_m": 15000.0,
            "distance_to_school_m": 2000.0,
            "distance_to_hospital_m": 3000.0,
            "distance_to_highway_m": 3000.0,
            "distance_to_commercial_hub_m": 3000.0,
        }
        weighted_score = 0.0
        total_weight = 0.0

        distance_feature_key_by_amenity = {
            "TRANSIT": "distance_to_transit_m",
            "CBD": "distance_to_cbd_m",
            "SCHOOL": "distance_to_school_m",
            "HOSPITAL": "distance_to_hospital_m",
            "HIGHWAY": "distance_to_highway_m",
            "COMMERCIAL_HUB": "distance_to_commercial_hub_m",
        }

        for amenity_name, poi_type, weight in amenity_specs:
            distance_m = await self._reference_repository.get_min_poi_distance_meters(
                lat=lat,
                lng=lng,
                city=city,
                poi_type=poi_type,
            )
            if distance_m is None:
                score = 50.0
                missing.append(amenity_name)
            else:
                score = self._score_distance(amenity_name=amenity_name, distance_m=distance_m)
                distances[distance_feature_key_by_amenity[amenity_name]] = float(distance_m)

            weighted_score += score * weight
            total_weight += weight
            components.append(
                {
                    "amenity": amenity_name,
                    "distance_meters": distance_m,
                    "score": score,
                    "weight": weight,
                }
            )

        ipi_score = round(weighted_score / total_weight, 2) if total_weight else 0.0
        return ipi_score, components, missing, distances

    def _score_distance(self, amenity_name: str, distance_m: float) -> float:
        if amenity_name == "TRANSIT":
            if distance_m < 500:
                return 100.0
            if distance_m <= 1500:
                return 80.0
            if distance_m <= 3000:
                return 60.0
            return 40.0
        if amenity_name == "CBD":
            if distance_m < 3000:
                return 100.0
            if distance_m <= 8000:
                return 75.0
            if distance_m <= 15000:
                return 55.0
            return 35.0
        if amenity_name == "SCHOOL":
            return 100.0 if distance_m < 500 else 70.0 if distance_m <= 1000 else 45.0
        if amenity_name == "HOSPITAL":
            return 100.0 if distance_m < 1000 else 70.0 if distance_m <= 3000 else 45.0
        if amenity_name == "HIGHWAY":
            return 25.0 if distance_m < 200 else 85.0 if distance_m <= 1000 else 60.0
        if amenity_name == "COMMERCIAL_HUB":
            return 100.0 if distance_m < 1000 else 75.0 if distance_m <= 3000 else 50.0
        return 50.0

    def _add_flag(
        self,
        flags: list[dict],
        code: str,
        severity: str,
        description: str,
    ) -> None:
        flags.append(self._flag(code, severity, description))

    def _compute_fraud_flags(
        self,
        *,
        subtype: str,
        carpet_area_sqft: float,
        built_up_area_sqft: float | None,
        legal_status_indicator: str | None,
        rera_registered: bool | None,
        listing_density_score: float,
        absorption_proxy: float,
        age_years: int,
        floor_number: int | None,
        has_lift: bool | None,
        active_listings_count: int,
    ) -> list[dict]:
        flags: list[dict] = []

        norms = {
            "APARTMENT": {"min": 300, "median": 900},
            "VILLA": {"min": 900, "median": 2200},
            "INDEPENDENT_HOUSE": {"min": 700, "median": 1600},
            "PLOT": {"min": 600, "median": 1800},
            "SHOP": {"min": 180, "median": 600},
            "WAREHOUSE": {"min": 700, "median": 2600},
        }
        threshold = norms.get(subtype, {"min": 300, "median": 900})

        if carpet_area_sqft < threshold["min"] * 0.7:
            self._add_flag(
                flags,
                "SIZE_BELOW_LOCALITY_NORM",
                "MEDIUM",
                "Carpet area appears below typical locality norms for subtype.",
            )
        if carpet_area_sqft > threshold["median"] * 3.0:
            self._add_flag(
                flags,
                "SIZE_ABOVE_LOCALITY_NORM",
                "HIGH",
                "Carpet area appears significantly above typical locality norms for subtype.",
            )

        if subtype == "APARTMENT" and built_up_area_sqft is not None and carpet_area_sqft > 0:
            ratio = float(built_up_area_sqft) / carpet_area_sqft
            if ratio < 1.10 or ratio > 1.60:
                self._add_flag(
                    flags,
                    "CONFIGURATION_ANOMALY",
                    "HIGH",
                    "Built-up to carpet ratio is outside expected apartment bounds.",
                )

        if legal_status_indicator == "DISPUTED":
            self._add_flag(
                flags,
                "DISPUTED_LEGAL_STATUS",
                "CRITICAL",
                "Legal status is marked as disputed.",
            )

        if subtype == "APARTMENT" and rera_registered is None:
            self._add_flag(
                flags,
                "RERA_REGISTRATION_UNVERIFIED",
                "LOW",
                "RERA registration status is missing for apartment subtype.",
            )

        if listing_density_score >= 0.75:
            self._add_flag(
                flags,
                "HIGH_MICRO_MARKET_COMPETITION",
                "MEDIUM",
                "Listing density indicates elevated micro-market competition.",
            )

        if absorption_proxy < 0.30:
            self._add_flag(
                flags,
                "LOW_MARKET_ABSORPTION",
                "HIGH",
                "Absorption proxy indicates weak demand conditions.",
            )

        if age_years > 20:
            self._add_flag(
                flags,
                "HIGH_AGE_DEPRECIATION_RISK",
                "MEDIUM",
                "Property age indicates elevated depreciation risk.",
            )

        if isinstance(floor_number, int) and floor_number > 4 and has_lift is False:
            self._add_flag(
                flags,
                "FLOOR_ACCESSIBILITY_CONCERN",
                "LOW",
                "Higher floor without lift may reduce resale fungibility.",
            )

        if active_listings_count < 5:
            self._add_flag(
                flags,
                "SPARSE_COMPARABLE_DATA",
                "MEDIUM",
                "Comparable listing coverage is sparse for this locality.",
            )

        return flags

    def _flag(self, code: str, severity: str, description: str) -> dict:
        return {
            "flag_code": code,
            "severity": severity,
            "description": description,
        }

    def _clamp(self, value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))
