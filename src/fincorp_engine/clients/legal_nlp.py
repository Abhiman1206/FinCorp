from __future__ import annotations

from fincorp_engine.api.schemas.requests import LegalStatusIndicator


class LegalNlpClient:
    """Phase 2 seam for legal/NLP signal extraction.

    This deterministic baseline can be replaced by provider-backed NLP
    inference without changing orchestrator or prediction contracts.
    """

    async def analyze_legal_text(
        self,
        legal_text: str,
        legal_status_indicator: str | None,
    ) -> dict:
        normalized = (legal_text or "").strip().lower()
        baseline_risk = self._baseline_risk(legal_status_indicator)
        if not normalized:
            return {
                "source": "none",
                "legal_risk_score": baseline_risk,
                "confidence": 0.0,
                "degraded": False,
                "notes": [],
            }

        risk = float(baseline_risk)
        confidence = 0.35
        notes: list[str] = []

        high_risk_terms = ("litigation", "dispute", "encumbrance", "stay order", "charge")
        medium_risk_terms = ("notice", "pending", "objection", "defect", "arrears")
        low_risk_terms = ("clear title", "no encumbrance", "release deed", "noc")

        if any(token in normalized for token in high_risk_terms):
            risk += 25.0
            confidence += 0.25
            notes.append("high_risk_terms_detected")

        if any(token in normalized for token in medium_risk_terms):
            risk += 12.0
            confidence += 0.15
            notes.append("medium_risk_terms_detected")

        if any(token in normalized for token in low_risk_terms):
            risk -= 18.0
            confidence += 0.15
            notes.append("low_risk_terms_detected")

        if len(normalized) >= 300:
            confidence += 0.10

        return {
            "source": "nlp",
            "legal_risk_score": round(self._clamp(risk, 0.0, 100.0), 2),
            "confidence": round(self._clamp(confidence, 0.0, 0.95), 4),
            "degraded": False,
            "notes": notes,
        }

    def _baseline_risk(self, legal_status_indicator: str | None) -> float:
        if legal_status_indicator == LegalStatusIndicator.CLEAR.value:
            return 20.0
        if legal_status_indicator == LegalStatusIndicator.SUSPECTED_ENCUMBRANCE.value:
            return 58.0
        if legal_status_indicator == LegalStatusIndicator.DISPUTED.value:
            return 85.0
        return 45.0

    def _clamp(self, value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))


legal_nlp_client = LegalNlpClient()