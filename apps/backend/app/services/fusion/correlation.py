"""Correlación multi-INT temporal, espacial y de entidad.

El resultado es siempre un **candidato** sujeto a revisión humana. No se
confunde coincidencia temporal con causalidad ni se declara una posición exacta
cuando la precisión de las fuentes no lo permite.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Iterable, Optional

from app.services.governance.tlp import TLP, coerce_tlp, most_restrictive


class Discipline(str, Enum):
    OSINT = "OSINT"
    SOCMINT = "SOCMINT"
    SIGINT = "SIGINT"
    HUMINT = "HUMINT"
    TECHINT = "TECHINT"
    FININT = "FININT"
    GEOINT = "GEOINT"
    MIXED = "MIXED"


class CorrelationStatus(str, Enum):
    CANDIDATE = "CANDIDATE"


@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lon: float

    def __post_init__(self) -> None:
        if not -90.0 <= float(self.lat) <= 90.0:
            raise ValueError("lat debe estar entre -90 y 90.")
        if not -180.0 <= float(self.lon) <= 180.0:
            raise ValueError("lon debe estar entre -180 y 180.")


@dataclass(frozen=True)
class Observation:
    """Observación de una disciplina sobre una entidad/selector."""

    observation_id: str
    discipline: Discipline
    observed_at: datetime
    entity_id: str = ""
    selectors: tuple[str, ...] = ()
    point: Optional[GeoPoint] = None
    precision_m: Optional[float] = None
    tlp: TLP = TLP.AMBER
    evidence_ids: tuple[str, ...] = ()
    attributes: dict[str, Any] = field(default_factory=dict)
    summary: str = ""

    def __post_init__(self) -> None:
        if not (self.observation_id or "").strip():
            raise ValueError("observation_id es obligatorio.")
        if not (self.entity_id or "").strip() and not self.selectors:
            raise ValueError(
                "La observación necesita entity_id o al menos un selector."
            )
        if self.observed_at.tzinfo is None:
            object.__setattr__(
                self, "observed_at", self.observed_at.replace(tzinfo=timezone.utc)
            )
        if self.precision_m is not None and self.precision_m < 0:
            raise ValueError("precision_m no puede ser negativa.")
        coerce_tlp(self.tlp)

    @property
    def selector_set(self) -> frozenset[str]:
        return frozenset(str(item) for item in self.selectors if str(item))


@dataclass(frozen=True)
class CorrelationCandidate:
    """Candidato explicable; ``confidence`` permanece ``None`` hasta revisión."""

    correlation_id: str
    disciplines: tuple[Discipline, ...]
    supporting_evidence_ids: tuple[str, ...]
    contradicting_evidence_ids: tuple[str, ...]
    temporal_window: dict[str, Any]
    spatial_precision: dict[str, Any]
    explanation: str
    observations: tuple[str, ...]
    match_basis: tuple[str, ...]
    tlp: TLP
    overlap_score: float
    status: CorrelationStatus = CorrelationStatus.CANDIDATE
    confidence: Optional[float] = None
    requires_human_review: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "correlation_id": self.correlation_id,
            "status": self.status.value,
            "disciplines": [item.value for item in self.disciplines],
            "supporting_evidence": list(self.supporting_evidence_ids),
            "contradicting_evidence": list(self.contradicting_evidence_ids),
            "temporal_window": dict(self.temporal_window),
            "spatial_precision": dict(self.spatial_precision),
            "confidence": self.confidence,
            "explanation": self.explanation,
            "requires_human_review": self.requires_human_review,
            "observations": list(self.observations),
            "match_basis": list(self.match_basis),
            "tlp": self.tlp.value,
            "overlap_score": round(self.overlap_score, 3),
        }


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def haversine_m(left: GeoPoint, right: GeoPoint) -> float:
    """Distancia ortodrómica en metros."""
    radius = 6_371_000.0
    lat1, lon1, lat2, lon2 = map(
        math.radians, (left.lat, left.lon, right.lat, right.lon)
    )
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(min(1.0, math.sqrt(a)))


def _conflicts(left: Observation, right: Observation) -> tuple[str, ...]:
    """Evidencias contradictorias por atributos incompatibles de la misma entidad."""
    if not left.entity_id or left.entity_id != right.entity_id:
        return ()
    conflicts: set[str] = set()
    for key in set(left.attributes) & set(right.attributes):
        left_value = left.attributes[key]
        right_value = right.attributes[key]
        if left_value is None or right_value is None:
            continue
        if str(left_value).strip().lower() != str(right_value).strip().lower():
            conflicts.update(left.evidence_ids)
            conflicts.update(right.evidence_ids)
    return tuple(sorted(conflicts))


def correlate(
    observations: Iterable[Observation],
    *,
    window_seconds: float,
    max_distance_m: float,
    min_disciplines: int = 2,
    limit: int = 100,
) -> list[CorrelationCandidate]:
    """Genera candidatos de correlación entre disciplinas distintas.

    Criterios: misma entidad o selector compartido, ventana temporal y (si hay
    coordenadas) proximidad compatible con la precisión declarada.
    """
    if window_seconds < 0:
        raise ValueError("window_seconds no puede ser negativo.")
    if max_distance_m < 0:
        raise ValueError("max_distance_m no puede ser negativo.")
    if min_disciplines < 2:
        raise ValueError("La correlación multi-INT exige al menos 2 disciplinas.")
    items = list(observations)
    candidates: list[CorrelationCandidate] = []

    for index, left in enumerate(items):
        for right in items[index + 1 :]:
            if left.discipline is right.discipline:
                continue
            delta_s = abs(
                (_as_utc(left.observed_at) - _as_utc(right.observed_at)).total_seconds()
            )
            if delta_s > window_seconds:
                continue

            basis: list[str] = ["temporal"]
            if left.entity_id and left.entity_id == right.entity_id:
                basis.append("entity")
            shared = left.selector_set & right.selector_set
            if shared:
                basis.append("selector")
            if "entity" not in basis and "selector" not in basis:
                continue

            spatial: dict[str, Any]
            distance: Optional[float] = None
            if left.point is not None and right.point is not None:
                distance = haversine_m(left.point, right.point)
                combined_precision = float(left.precision_m or 0) + float(
                    right.precision_m or 0
                )
                if distance > max_distance_m + combined_precision:
                    continue
                basis.append("spatial")
                spatial = {
                    "distance_m": round(distance, 1),
                    "precision_a_m": left.precision_m,
                    "precision_b_m": right.precision_m,
                    "combined_precision_m": combined_precision,
                    "approximate": True,
                    "exact_position_claimed": False,
                }
            else:
                spatial = {
                    "distance_m": None,
                    "precision_a_m": left.precision_m,
                    "precision_b_m": right.precision_m,
                    "combined_precision_m": None,
                    "approximate": True,
                    "exact_position_claimed": False,
                    "status": "not_assessed",
                }

            contradicting = _conflicts(left, right)
            supporting = tuple(sorted(set(left.evidence_ids) | set(right.evidence_ids)))
            tlp = most_restrictive([left.tlp, right.tlp])
            temporal_score = 1.0 - (delta_s / window_seconds if window_seconds else 1.0)
            if distance is None:
                spatial_score = 0.5
            else:
                allowed = max_distance_m + float(left.precision_m or 0) + float(
                    right.precision_m or 0
                )
                spatial_score = 1.0 - min(1.0, distance / allowed) if allowed else 0.0
            overlap = max(0.0, 0.5 * temporal_score + 0.5 * spatial_score)

            reasons = [
                f"ventana temporal Δ={delta_s:.0f}s (≤{window_seconds:.0f}s)",
                f"base de coincidencia: {', '.join(sorted(set(basis)))}",
            ]
            if distance is not None:
                reasons.append(
                    f"distancia {distance:.0f}m con precisión combinada "
                    f"{float(left.precision_m or 0) + float(right.precision_m or 0):.0f}m "
                    "(posición aproximada, no exacta)"
                )
            else:
                reasons.append("sin coordenadas suficientes: no se evalúa proximidad física")
            if contradicting:
                reasons.append(
                    "atributos incompatibles para la misma entidad: se conserva la contradicción"
                )
            reasons.append("coincidencia no implica identidad ni causalidad")

            candidates.append(
                CorrelationCandidate(
                    correlation_id=str(uuid.uuid4()),
                    disciplines=tuple(sorted({left.discipline, right.discipline}, key=lambda d: d.value)),
                    supporting_evidence_ids=supporting,
                    contradicting_evidence_ids=contradicting,
                    temporal_window={
                        "from": min(_as_utc(left.observed_at), _as_utc(right.observed_at)).isoformat(),
                        "to": max(_as_utc(left.observed_at), _as_utc(right.observed_at)).isoformat(),
                        "delta_s": delta_s,
                    },
                    spatial_precision=spatial,
                    explanation="; ".join(reasons),
                    observations=(left.observation_id, right.observation_id),
                    match_basis=tuple(sorted(set(basis))),
                    tlp=tlp,
                    overlap_score=overlap,
                )
            )

    candidates.sort(key=lambda item: (-item.overlap_score, item.correlation_id))
    return candidates[: max(0, limit)]


__all__ = [
    "CorrelationCandidate",
    "CorrelationStatus",
    "Discipline",
    "GeoPoint",
    "Observation",
    "correlate",
    "haversine_m",
]
