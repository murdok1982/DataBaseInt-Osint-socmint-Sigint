"""Exportador GeoJSON con incertidumbre espacial explícita."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from app.services.governance.tlp import TLP, coerce_tlp


class GeoError(ValueError):
    """Observación geográfica inválida."""


@dataclass(frozen=True)
class GeoObservation:
    observation_id: str
    lat: float
    lon: float
    precision_m: float
    observed_at: Optional[datetime] = None
    tlp: TLP = TLP.AMBER
    evidence_ids: tuple[str, ...] = ()
    label: str = ""

    def __post_init__(self) -> None:
        if not (self.observation_id or "").strip():
            raise GeoError("observation_id es obligatorio.")
        if not -90.0 <= float(self.lat) <= 90.0:
            raise GeoError("lat fuera de rango.")
        if not -180.0 <= float(self.lon) <= 180.0:
            raise GeoError("lon fuera de rango.")
        if float(self.precision_m) < 0:
            raise GeoError("precision_m no puede ser negativa.")
        coerce_tlp(self.tlp)


def _seconds(precision_m: float) -> tuple[float, float]:
    """Convierte una precisión métrica en un delta aproximado de grados."""
    # 1 grado de latitud ≈ 111_320 m; se usa una cota conservadora.
    delta = max(float(precision_m), 1.0) / 111_320.0
    return delta, delta


def observation_to_feature(
    observation: GeoObservation, *, polygon_threshold_m: float = 1000.0
) -> dict[str, Any]:
    """Convierte una observación; lo aproximado se dibuja como área, no punto."""
    properties: dict[str, Any] = {
        "observation_id": observation.observation_id,
        "label": observation.label,
        "tlp": observation.tlp.value,
        "precision_m": observation.precision_m,
        "evidence_ids": list(observation.evidence_ids),
        "approximate": True,
        "exact_position_claimed": False,
    }
    if observation.observed_at:
        properties["observed_at"] = observation.observed_at.astimezone(timezone.utc).isoformat()
    if observation.precision_m >= polygon_threshold_m:
        dlat, dlon = _seconds(observation.precision_m)
        coordinates = [
            [observation.lon - dlon, observation.lat - dlat],
            [observation.lon + dlon, observation.lat - dlat],
            [observation.lon + dlon, observation.lat + dlat],
            [observation.lon - dlon, observation.lat + dlat],
            [observation.lon - dlon, observation.lat - dlat],
        ]
        geometry = {"type": "Polygon", "coordinates": [coordinates]}
        properties["geometry_kind"] = "uncertainty_area"
    else:
        geometry = {"type": "Point", "coordinates": [observation.lon, observation.lat]}
        properties["geometry_kind"] = "approximate_point"
    return {"type": "Feature", "geometry": geometry, "properties": properties}


def export_geojson(
    observations: Iterable[GeoObservation],
    *,
    name: str = "OSINT Nexus GEOINT",
) -> dict[str, Any]:
    """FeatureCollection; nunca declara posiciones exactas."""
    return {
        "type": "FeatureCollection",
        "name": name,
        "features": [observation_to_feature(item) for item in observations],
        "metadata": {
            "disclaimer": "Todas las posiciones son aproximadas; no se declara exactitud.",
            "exact_position_claimed": False,
        },
    }


__all__ = [
    "GeoError",
    "GeoObservation",
    "export_geojson",
    "observation_to_feature",
]
