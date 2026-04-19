from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

FEATURE_ORDER: tuple[str, ...] = (
    "circle_rate_psf",
    "ipi_score",
    "neighbourhood_quality_score",
    "carpet_area_sqft",
    "age_bracket_encoded",
    "floor_ratio",
    "configuration_fungibility_score",
    "listing_density_score",
    "absorption_proxy",
    "price_to_asking_ratio",
    "property_type_encoded",
    "city_tier_encoded",
)


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def _scaled_features(features: dict) -> dict[str, float]:
    return {
        "circle_rate_psf": float(features.get("circle_rate_psf", 0.0)) / 10_000.0,
        "ipi_score": float(features.get("ipi_score", 50.0)) / 100.0,
        "neighbourhood_quality_score": float(features.get("neighbourhood_quality_score", 50.0))
        / 100.0,
        "carpet_area_sqft": float(features.get("carpet_area_sqft", 0.0)) / 1_000.0,
        "age_bracket_encoded": float(features.get("age_bracket_encoded", 1.0)),
        "floor_ratio": float(features.get("floor_ratio", 0.0)),
        "configuration_fungibility_score": float(
            features.get("configuration_fungibility_score", 0.7)
        ),
        "listing_density_score": float(features.get("listing_density_score", 0.5)),
        "absorption_proxy": float(features.get("absorption_proxy", 0.5)),
        "price_to_asking_ratio": float(features.get("price_to_asking_ratio", 0.95)),
        "property_type_encoded": float(features.get("property_type_encoded", 0.0)),
        "city_tier_encoded": float(features.get("city_tier_encoded", 2.0)),
    }


def map_feature_vector(features: dict) -> list[float]:
    scaled = _scaled_features(features)
    return [scaled[name] for name in FEATURE_ORDER]


@dataclass(frozen=True)
class QuantileResult:
    lower_bound: float
    median_estimate: float
    upper_bound: float


class DeterministicQuantileAdapter:
    model_version = "fallback-deterministic"

    def predict(self, *, features: dict) -> QuantileResult:
        circle_rate_psf = max(float(features.get("circle_rate_psf", 0.0)), 1.0)
        area = max(float(features.get("carpet_area_sqft", 0.0)), 1.0)

        ipi_norm = _clamp(float(features.get("ipi_score", 50.0)) / 100.0, 0.0, 1.0)
        nqh_norm = _clamp(
            float(features.get("neighbourhood_quality_score", 50.0)) / 100.0, 0.0, 1.0
        )
        fungibility_norm = _clamp(
            float(features.get("configuration_fungibility_score", 0.7)), 0.3, 1.2
        )
        absorption = _clamp(float(features.get("absorption_proxy", 0.5)), 0.0, 1.0)
        listing_density = _clamp(
            float(features.get("listing_density_score", 0.5)), 0.0, 1.0
        )
        price_to_asking = _clamp(
            float(features.get("price_to_asking_ratio", 0.95)), 0.7, 1.2
        )
        age_bracket = int(features.get("age_bracket_encoded", 1))
        city_tier = int(features.get("city_tier_encoded", 2))

        location_factor = 0.85 + 0.20 * ipi_norm + 0.10 * nqh_norm
        market_factor = 0.90 + 0.25 * absorption - 0.10 * max(0.0, listing_density - 0.65)
        demand_factor = 0.90 + 0.18 * (price_to_asking - 0.90)
        age_factor = {0: 1.04, 1: 0.98, 2: 0.88}.get(age_bracket, 0.92)
        city_factor = 1.03 if city_tier == 1 else 0.98

        blended_factor = _clamp(
            location_factor
            * market_factor
            * demand_factor
            * age_factor
            * city_factor
            * fungibility_norm,
            0.75,
            1.45,
        )
        median_psf = circle_rate_psf * blended_factor
        median_estimate = median_psf * area

        spread = _clamp(
            0.12
            + 0.20 * max(0.0, 0.35 - absorption)
            + 0.10 * max(0.0, listing_density - 0.75)
            + (0.06 if age_bracket == 2 else 0.0),
            0.08,
            0.48,
        )
        lower_bound = median_estimate * (1 - spread)
        upper_bound = median_estimate * (1 + spread)
        return QuantileResult(
            lower_bound=lower_bound,
            median_estimate=median_estimate,
            upper_bound=upper_bound,
        )


class ArtifactQuantileAdapter:
    def __init__(
        self,
        *,
        model_version: str,
        p50_intercept: float,
        p50_weights: dict,
        spread_base: float,
        spread_weights: dict,
    ) -> None:
        self.model_version = model_version
        self._p50_intercept = p50_intercept
        self._p50_weights = p50_weights
        self._spread_base = spread_base
        self._spread_weights = spread_weights

    @classmethod
    def from_json_file(cls, artifact_path: str) -> ArtifactQuantileAdapter:
        data = json.loads(Path(artifact_path).read_text(encoding="utf-8"))

        model_version = str(data.get("model_version", "artifact-unknown"))
        p50 = data.get("p50", {})
        spread = data.get("spread", {})

        if not isinstance(p50, dict) or not isinstance(spread, dict):
            raise ValueError("Artifact must define p50 and spread dictionaries")

        p50_intercept = float(p50.get("intercept", 1.0))
        p50_weights = p50.get("weights", {})
        spread_base = float(spread.get("base", 0.18))
        spread_weights = spread.get("weights", {})

        if not isinstance(p50_weights, dict) or not isinstance(spread_weights, dict):
            raise ValueError("Artifact weights must be dictionaries")

        return cls(
            model_version=model_version,
            p50_intercept=p50_intercept,
            p50_weights=p50_weights,
            spread_base=spread_base,
            spread_weights=spread_weights,
        )

    def predict(self, *, features: dict) -> QuantileResult:
        scaled = _scaled_features(features)
        circle_rate_psf = max(float(features.get("circle_rate_psf", 0.0)), 1.0)
        area = max(float(features.get("carpet_area_sqft", 0.0)), 1.0)

        multiplier = self._p50_intercept
        for name, weight in self._p50_weights.items():
            multiplier += float(weight) * float(scaled.get(name, 0.0))
        multiplier = _clamp(multiplier, 0.55, 2.25)

        median_psf = circle_rate_psf * multiplier
        median_estimate = median_psf * area

        spread = self._spread_base
        for name, weight in self._spread_weights.items():
            spread += float(weight) * float(scaled.get(name, 0.0))
        spread = _clamp(spread, 0.08, 0.50)

        lower_bound = median_estimate * (1 - spread)
        upper_bound = median_estimate * (1 + spread)
        return QuantileResult(
            lower_bound=lower_bound,
            median_estimate=median_estimate,
            upper_bound=upper_bound,
        )
