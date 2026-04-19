from __future__ import annotations


class VisionClient:
    """Phase 2 seam for image-based condition analysis.

    This deterministic baseline can be replaced by a provider-backed model
    without changing orchestrator or module contracts.
    """

    async def analyze_property_images(self, images: list[dict]) -> dict:
        if not images:
            return {
                "source": "none",
                "condition_score": 50.0,
                "confidence": 0.0,
                "degraded": False,
                "notes": [],
            }

        trust_weight = {
            "HIGH": 1.0,
            "MEDIUM": 0.75,
            "LOW": 0.55,
        }
        weights = [
            trust_weight.get(str(item.get("source_trust", "MEDIUM")), 0.75)
            for item in images
        ]
        avg_weight = sum(weights) / max(len(weights), 1)

        # Keep baseline centered at 50 with a bounded spread from source quality.
        condition_score = self._clamp(50.0 + ((avg_weight - 0.75) * 40.0), 35.0, 85.0)
        confidence = self._clamp(
            0.20 + (0.08 * min(len(images), 5)) + ((avg_weight - 0.5) * 0.50),
            0.15,
            0.95,
        )

        return {
            "source": "image",
            "condition_score": round(condition_score, 2),
            "confidence": round(confidence, 4),
            "degraded": False,
            "notes": [],
        }

    def _clamp(self, value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))


vision_client = VisionClient()
