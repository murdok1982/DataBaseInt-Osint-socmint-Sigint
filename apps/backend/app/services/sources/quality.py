"""Puntuación de calidad de fuentes, sin colapsar dimensiones heterogéneas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from app.services.sources.registry import SourceProfile

#: Pesos explícitos (suman 1.0). Se documentan para que el analista pueda
#: reinterpretar la puntuación; no se oculta en una caja negra.
WEIGHTS = {
    "reliability": 0.35,
    "freshness": 0.25,
    "availability": 0.15,
    "coverage": 0.10,
    "bias": 0.10,
    "independence": 0.05,
}


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class SourceQualityScore:
    """Componentes de calidad (0–1) y total ponderado (0–100)."""

    reliability: float
    freshness: float
    availability: float
    coverage: float
    bias: float
    independence: float

    def __post_init__(self) -> None:
        for name in ("reliability", "freshness", "availability", "coverage", "bias", "independence"):
            value = getattr(self, name)
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} debe estar entre 0 y 1.")

    @property
    def total(self) -> float:
        return round(
            100.0
            * (
                self.reliability * WEIGHTS["reliability"]
                + self.freshness * WEIGHTS["freshness"]
                + self.availability * WEIGHTS["availability"]
                + self.coverage * WEIGHTS["coverage"]
                + (1.0 - self.bias) * WEIGHTS["bias"]
                + self.independence * WEIGHTS["independence"]
            ),
            2,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "reliability": round(self.reliability, 3),
            "freshness": round(self.freshness, 3),
            "availability": round(self.availability, 3),
            "coverage": round(self.coverage, 3),
            "bias": round(self.bias, 3),
            "independence": round(self.independence, 3),
            "total": self.total,
            "weights": WEIGHTS,
        }


@dataclass(frozen=True)
class SourceQuality:
    """Evaluación completa de una fuente."""

    source_id: str
    score: SourceQualityScore
    warnings: tuple[str, ...] = field(default_factory=tuple)
    age_days: float = 0.0
    stale: bool = False
    available: bool = True

    def to_dict(self) -> dict[str, object]:
        return {
            "source_id": self.source_id,
            "score": self.score.to_dict(),
            "warnings": list(self.warnings),
            "age_days": round(self.age_days, 2),
            "stale": self.stale,
            "available": self.available,
        }


def _freshness(age_days: float, expected_days: int) -> float:
    if age_days <= expected_days:
        return 1.0
    overdue = age_days - expected_days
    return max(0.0, 1.0 - overdue / max(1.0, expected_days * 2.0))


def evaluate_source(
    source: SourceProfile,
    *,
    now: Optional[datetime] = None,
    republication_ratio: float = 0.0,
) -> SourceQuality:
    """Evalúa una fuente y devuelve componentes + alertas.

    :param republication_ratio: proporción de referencias duplicadas del corpus
        (0–1); reduce la independencia efectiva de la fuente.
    """
    if not 0.0 <= float(republication_ratio) <= 1.0:
        raise ValueError("republication_ratio debe estar entre 0 y 1.")
    current = _as_utc(now or _utc_now())
    age_days = max(0.0, (current - _as_utc(source.last_validated_at)).total_seconds() / 86400)
    freshness = _freshness(age_days, source.expected_freshness_days)
    warnings: list[str] = []
    if not source.available:
        warnings.append("UNAVAILABLE")
    if age_days > source.expected_freshness_days:
        warnings.append("STALE")
    if source.bias >= 0.7:
        warnings.append("HIGH_BIAS")
    if republication_ratio > 0:
        warnings.append("REPUBLICATIONS_DETECTED")
    if not source.owner_known:
        warnings.append("OWNER_UNKNOWN")

    score = SourceQualityScore(
        reliability=source.reliability_score,
        freshness=freshness,
        availability=1.0 if source.available else 0.0,
        coverage=float(source.coverage),
        bias=float(source.bias),
        independence=max(0.0, 1.0 - float(republication_ratio)),
    )
    return SourceQuality(
        source_id=source.source_id,
        score=score,
        warnings=tuple(sorted(set(warnings))),
        age_days=age_days,
        stale=age_days > source.expected_freshness_days,
        available=source.available,
    )


__all__ = [
    "WEIGHTS",
    "SourceQuality",
    "SourceQualityScore",
    "evaluate_source",
]
