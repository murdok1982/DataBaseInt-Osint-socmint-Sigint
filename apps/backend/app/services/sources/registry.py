"""Registro de fuentes y sus atributos de calidad."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class SourceCategory(str, Enum):
    OSINT = "OSINT"
    SOCMINT = "SOCMINT"
    HUMINT = "HUMINT"
    SIGINT = "SIGINT"
    GEOINT = "GEOINT"
    TECHINT = "TECHINT"
    FININT = "FININT"
    MIXED = "MIXED"


RELIABILITY_SCORES: dict[str, float] = {
    "A": 1.0,
    "B": 0.85,
    "C": 0.65,
    "D": 0.45,
    "E": 0.25,
    "F": 0.0,
}


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


@dataclass
class SourceProfile:
    """Metadatos de una fuente autorizada."""

    source_id: str
    name: str
    category: SourceCategory
    reliability: str
    independence_key: str
    last_validated_at: datetime
    terms_of_use: str
    acquisition_method: str = "manual"
    expected_freshness_days: int = 30
    coverage: float = 0.5
    bias: float = 0.0
    available: bool = True
    owner_known: bool = False
    url: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if not (self.source_id or "").strip():
            raise ValueError("source_id es obligatorio.")
        if not (self.name or "").strip():
            raise ValueError("El nombre de la fuente es obligatorio.")
        if str(self.reliability).upper() not in RELIABILITY_SCORES:
            raise ValueError("reliability debe ser A-F.")
        if not (self.independence_key or "").strip():
            raise ValueError("independence_key es obligatorio (agrupa republicaciones).")
        if not (self.terms_of_use or "").strip():
            raise ValueError("Las condiciones de uso deben estar documentadas.")
        if not 0.0 <= float(self.coverage) <= 1.0:
            raise ValueError("coverage debe estar entre 0 y 1.")
        if not 0.0 <= float(self.bias) <= 1.0:
            raise ValueError("bias debe estar entre 0 y 1.")
        if int(self.expected_freshness_days) < 1:
            raise ValueError("expected_freshness_days debe ser >= 1.")
        self.reliability = str(self.reliability).upper()

    @property
    def reliability_score(self) -> float:
        return RELIABILITY_SCORES[self.reliability]

    def to_dict(self) -> dict[str, object]:
        return {
            "source_id": self.source_id,
            "name": self.name,
            "category": self.category.value,
            "reliability": self.reliability,
            "independence_key": self.independence_key,
            "last_validated_at": self.last_validated_at.astimezone(timezone.utc).isoformat(),
            "terms_of_use": self.terms_of_use,
            "acquisition_method": self.acquisition_method,
            "expected_freshness_days": self.expected_freshness_days,
            "coverage": self.coverage,
            "bias": self.bias,
            "available": self.available,
            "owner_known": self.owner_known,
            "url": self.url,
        }


class SourceRegistry:
    """Registro en memoria de fuentes (adaptable a `intel.source_registry`)."""

    def __init__(self) -> None:
        self._sources: dict[str, SourceProfile] = {}

    def add(self, source: SourceProfile) -> SourceProfile:
        if source.source_id in self._sources:
            raise ValueError(f"Fuente duplicada: {source.source_id}")
        self._sources[source.source_id] = source
        return source

    def get(self, source_id: str) -> SourceProfile | None:
        return self._sources.get(source_id)

    def require(self, source_id: str) -> SourceProfile:
        source = self.get(source_id)
        if source is None:
            raise KeyError(f"Fuente desconocida: {source_id}")
        return source

    def list(self, *, available: Optional[bool] = None) -> list[SourceProfile]:
        items = list(self._sources.values())
        if available is not None:
            items = [source for source in items if source.available is available]
        return sorted(items, key=lambda source: source.source_id)

    def mark_unavailable(self, source_id: str, *, reason: str = "") -> SourceProfile:
        source = self.require(source_id)
        source.available = False
        source.notes = (source.notes + f" | no disponible: {reason}").strip(" |")
        return source

    def validate_now(self, source_id: str, *, now: Optional[datetime] = None) -> SourceProfile:
        source = self.require(source_id)
        source.last_validated_at = now or _utc_now()
        source.available = True
        return source

    def __len__(self) -> int:
        return len(self._sources)


__all__ = [
    "RELIABILITY_SCORES",
    "SourceCategory",
    "SourceProfile",
    "SourceRegistry",
]
