"""Código Almirantazgo ``[A-F][1-6]`` evaluado **por aserción**.

No se usa una única puntuación de confianza para representar conceptos
distintos. :class:`AdmiraltyAssessment` expone por separado:

* fiabilidad de la fuente (A–F),
* credibilidad de la información (1–6),
* confianza de extracción,
* calidad de correlación,
* incertidumbre temporal,
* precisión espacial.

``overall_confidence`` es una **derivada explícita** para la UI; nunca sustituye
a los componentes ni se presenta como probabilidad calibrada.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

_ADMIRALTY = re.compile(r"^([A-F])([1-6])$")

_RELIABILITY_LABELS = {
    "A": "Completamente fiable",
    "B": "Normalmente fiable",
    "C": "Bastante fiable",
    "D": "No normalmente fiable",
    "E": "Poco fiable",
    "F": "Fiabilidad no evaluable",
}
_CREDIBILITY_LABELS = {
    "1": "Confirmada por otras fuentes",
    "2": "Probablemente cierta",
    "3": "Posiblemente cierta",
    "4": "Dudosa",
    "5": "Improbable",
    "6": "Credibilidad no evaluable",
}
_RELIABILITY_SCORE = {"A": 1.0, "B": 0.85, "C": 0.65, "D": 0.45, "E": 0.25, "F": 0.0}
_CREDIBILITY_SCORE = {"1": 1.0, "2": 0.8, "3": 0.6, "4": 0.4, "5": 0.2, "6": 0.0}


class Reliability(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"


@dataclass(frozen=True)
class AdmiraltyCode:
    """Par fuente/credibilidad de una aserción concreta."""

    source: Reliability
    information: int

    def __post_init__(self) -> None:
        if self.information not in range(1, 7):
            raise ValueError("La credibilidad debe estar entre 1 y 6.")

    @classmethod
    def parse(cls, value: str | "AdmiraltyCode") -> "AdmiraltyCode":
        """Parsea ``B2``; rechaza cualquier otro formato."""
        if isinstance(value, cls):
            return value
        match = _ADMIRALTY.match((value or "").strip().upper())
        if not match:
            raise ValueError(
                f"Código Almirantazgo inválido: {value!r} (formato [A-F][1-6])."
            )
        return cls(source=Reliability(match.group(1)), information=int(match.group(2)))

    @property
    def value(self) -> str:
        return f"{self.source.value}{self.information}"

    @property
    def source_reliability_score(self) -> float:
        return _RELIABILITY_SCORE[self.source.value]

    @property
    def information_credibility_score(self) -> float:
        return _CREDIBILITY_SCORE[str(self.information)]

    def labels(self) -> dict[str, str]:
        return {
            "source": _RELIABILITY_LABELS[self.source.value],
            "information": _CREDIBILITY_LABELS[str(self.information)],
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.value,
            "source": self.source.value,
            "information": self.information,
            "labels": self.labels(),
            "source_reliability_score": self.source_reliability_score,
            "information_credibility_score": self.information_credibility_score,
        }


@dataclass(frozen=True)
class AdmiraltyAssessment:
    """Evaluación estructurada y explicable de una aserción."""

    code: AdmiraltyCode
    extraction_confidence: float
    correlation_quality: float
    temporal_uncertainty_s: float
    spatial_precision_m: Optional[float] = None
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in ("extraction_confidence", "correlation_quality"):
            value = float(getattr(self, name))
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} debe estar entre 0 y 1.")
        if self.temporal_uncertainty_s < 0:
            raise ValueError("temporal_uncertainty_s no puede ser negativa.")
        if self.spatial_precision_m is not None and self.spatial_precision_m < 0:
            raise ValueError("spatial_precision_m no puede ser negativa.")

    @property
    def temporal_uncertainty_label(self) -> str:
        seconds = self.temporal_uncertainty_s
        if seconds <= 60:
            return "high"
        if seconds <= 900:
            return "medium"
        if seconds <= 86400:
            return "low"
        return "very_low"

    @property
    def spatial_precision_label(self) -> str:
        if self.spatial_precision_m is None:
            return "unknown"
        if self.spatial_precision_m <= 50:
            return "high"
        if self.spatial_precision_m <= 500:
            return "medium"
        if self.spatial_precision_m <= 5000:
            return "low"
        return "very_low"

    @property
    def overall_confidence(self) -> float:
        """Derivada 0–100 para la UI; **no** es una probabilidad calibrada."""
        temporal = {"high": 1.0, "medium": 0.7, "low": 0.4, "very_low": 0.2}[
            self.temporal_uncertainty_label
        ]
        spatial = {
            "high": 1.0,
            "medium": 0.75,
            "low": 0.5,
            "very_low": 0.25,
            "unknown": 0.3,
        }[self.spatial_precision_label]
        score = (
            self.code.source_reliability_score * 0.30
            + self.code.information_credibility_score * 0.25
            + float(self.extraction_confidence) * 0.20
            + float(self.correlation_quality) * 0.15
            + temporal * 0.05
            + spatial * 0.05
        )
        return round(100.0 * score, 2)

    def to_dict(self) -> dict[str, object]:
        return {
            "admiralty": self.code.to_dict(),
            "components": {
                "source_reliability": self.code.source_reliability_score,
                "information_credibility": self.code.information_credibility_score,
                "extraction_confidence": self.extraction_confidence,
                "correlation_quality": self.correlation_quality,
                "temporal_uncertainty_s": self.temporal_uncertainty_s,
                "temporal_uncertainty": self.temporal_uncertainty_label,
                "spatial_precision_m": self.spatial_precision_m,
                "spatial_precision": self.spatial_precision_label,
            },
            "derived_confidence": self.overall_confidence,
            "derived_confidence_label": "UI only; not a calibrated probability",
            "evidence_ids": list(self.evidence_ids),
        }


def evaluate_assertion(
    code: str | AdmiraltyCode,
    *,
    extraction_confidence: float = 0.8,
    correlation_quality: float = 0.6,
    temporal_uncertainty_s: float = 300.0,
    spatial_precision_m: Optional[float] = None,
    evidence_ids: tuple[str, ...] = (),
) -> AdmiraltyAssessment:
    """Construye una evaluación Almirantazgo por aserción."""
    return AdmiraltyAssessment(
        code=AdmiraltyCode.parse(code),
        extraction_confidence=float(extraction_confidence),
        correlation_quality=float(correlation_quality),
        temporal_uncertainty_s=float(temporal_uncertainty_s),
        spatial_precision_m=spatial_precision_m,
        evidence_ids=tuple(evidence_ids),
    )


__all__ = [
    "AdmiraltyAssessment",
    "AdmiraltyCode",
    "Reliability",
    "evaluate_assertion",
]
