"""Correlación de telemetría SIGINT sintética o autorizada.

No se construyen trayectorias: un cluster es una agrupación temporal/espacial
aproximada que exige revisión humana. ``exact_position_claimed`` es siempre
``False``.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable

from app.services.governance.tlp import most_restrictive
from app.services.sigint.models import Coordinate, SigintEvent


@dataclass(frozen=True)
class SigintCluster:
    cluster_id: str
    token: str
    observable_type: str
    event_ids: tuple[str, ...]
    sensor_ids: tuple[str, ...]
    from_at: datetime
    to_at: datetime
    center: Coordinate | None
    radius_m: float | None
    combined_precision_m: float | None
    explanation: str
    tlp: str
    requires_human_review: bool = True
    approximate: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "cluster_id": self.cluster_id,
            "token": self.token,
            "observable_type": self.observable_type,
            "event_ids": list(self.event_ids),
            "sensor_ids": list(self.sensor_ids),
            "from": self.from_at.astimezone(timezone.utc).isoformat(),
            "to": self.to_at.astimezone(timezone.utc).isoformat(),
            "center": self.center.to_dict() if self.center else None,
            "radius_m": self.radius_m,
            "combined_precision_m": self.combined_precision_m,
            "approximate": self.approximate,
            "exact_position_claimed": False,
            "trajectory_inferred": False,
            "explanation": self.explanation,
            "tlp": self.tlp,
            "requires_human_review": self.requires_human_review,
        }


def _haversine(left: Coordinate, right: Coordinate) -> float:
    radius = 6_371_000.0
    lat1, lon1, lat2, lon2 = map(
        math.radians, (left.lat, left.lon, right.lat, right.lon)
    )
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(min(1.0, math.sqrt(a)))


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def correlate_sigint(
    events: Iterable[SigintEvent],
    *,
    window_seconds: float = 300.0,
    max_distance_m: float = 500.0,
    limit: int = 50,
) -> list[SigintCluster]:
    """Agrupa eventos del mismo token dentro de una ventana y distancia.

    La distancia se compara con ``max_distance_m + precisiones``; si falta
    geolocalización, el cluster se emite igualmente como temporal y se marca
    ``center=None``.
    """
    if window_seconds < 0 or max_distance_m < 0:
        raise ValueError("La ventana y la distancia no pueden ser negativas.")

    groups: dict[str, list[SigintEvent]] = {}
    for event in events:
        groups.setdefault(event.token, []).append(event)

    clusters: list[SigintCluster] = []
    for token, items in groups.items():
        ordered = sorted(items, key=lambda item: _as_utc(item.observed_at))
        current: list[SigintEvent] = []
        for event in ordered:
            if not current:
                current = [event]
                continue
            delta = (
                _as_utc(event.observed_at) - _as_utc(current[0].observed_at)
            ).total_seconds()
            if delta > window_seconds:
                if len(current) >= 2:
                    clusters.append(_build_cluster(token, current, max_distance_m))
                current = [event]
                continue
            if not _spatially_compatible(current, event, max_distance_m):
                if len(current) >= 2:
                    clusters.append(_build_cluster(token, current, max_distance_m))
                current = [event]
                continue
            current.append(event)
        if len(current) >= 2:
            clusters.append(_build_cluster(token, current, max_distance_m))

    clusters.sort(key=lambda cluster: (cluster.from_at, cluster.cluster_id))
    return clusters[: max(0, limit)]


def _spatially_compatible(
    current: list[SigintEvent], candidate: SigintEvent, max_distance_m: float
) -> bool:
    points = [event.point for event in current if event.point is not None]
    if candidate.point is None or not points:
        # Sin geolocalización no se puede refutar la compatibilidad: el cluster
        # queda marcado como temporal y sin centro.
        return True
    precision = sum(float(event.precision_m or 0) for event in current) + float(
        candidate.precision_m or 0
    )
    return all(
        _haversine(point, candidate.point) <= max_distance_m + precision
        for point in points
    )


def _build_cluster(
    token: str, events: list[SigintEvent], max_distance_m: float
) -> SigintCluster:
    points = [event.point for event in events if event.point is not None]
    center: Coordinate | None = None
    radius: float | None = None
    combined_precision: float | None = None
    if points:
        center = Coordinate(
            sum(point.lat for point in points) / len(points),
            sum(point.lon for point in points) / len(points),
        )
        combined_precision = sum(float(event.precision_m or 0) for event in events)
        radius = max(_haversine(center, point) for point in points) + combined_precision
        spatial_note = (
            f"centro aproximado con precisión combinada {combined_precision:.0f}m; "
            "no representa una posición exacta ni una trayectoria"
        )
    else:
        spatial_note = "sin coordenadas: solo se afirma coincidencia temporal"
    times = [_as_utc(event.observed_at) for event in events]
    return SigintCluster(
        cluster_id=str(uuid.uuid4()),
        token=token,
        observable_type=events[0].observable_type.value,
        event_ids=tuple(event.event_id for event in events),
        sensor_ids=tuple(sorted({event.sensor_id for event in events})),
        from_at=min(times),
        to_at=max(times),
        center=center,
        radius_m=round(radius, 1) if radius is not None else None,
        combined_precision_m=combined_precision,
        explanation=(
            f"{len(events)} eventos del mismo token en una ventana de "
            f"{max_distance_m:.0f}m; {spatial_note}. Requiere revisión humana."
        ),
        tlp=most_restrictive([event.tlp for event in events]).value,
        requires_human_review=True,
        approximate=True,
    )


__all__ = ["SigintCluster", "correlate_sigint"]
