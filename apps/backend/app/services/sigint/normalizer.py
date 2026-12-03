"""Normalización SIGINT: sin contenido privado y sin selectores en claro."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Optional

from app.services.governance.pseudonymization import Pseudonymizer
from app.services.governance.tlp import TLP, coerce_tlp, most_restrictive
from app.services.sigint.models import (
    FORBIDDEN_METADATA_KEYS,
    Coordinate,
    ObservableType,
    SigintEvent,
    SigintPolicyViolation,
)
from app.services.sigint.registry import SensorRegistry


def _assert_safe_metadata(value: Any, *, path: str = "metadata") -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            normalized = str(key).strip().lower()
            if normalized in FORBIDDEN_METADATA_KEYS:
                raise SigintPolicyViolation(
                    f"Campo prohibido en telemetría: {path}.{key}. "
                    "No se acepta contenido de comunicaciones privadas."
                )
            _assert_safe_metadata(item, path=f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _assert_safe_metadata(item, path=f"{path}[{index}]")


_COORD = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)\s*$")


class SigintNormalizer:
    """Normaliza telemetría autorizada y pseudonimiza sus selectores."""

    def __init__(
        self,
        registry: SensorRegistry,
        key: str | bytes,
        *,
        now_fn: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self.registry = registry
        self.pseudonymizer = Pseudonymizer(key)
        self.now_fn = now_fn or (lambda: datetime.now(tz=timezone.utc))

    def normalize(
        self,
        *,
        sensor_id: str,
        observable_type: ObservableType | str,
        value: str,
        mission_id: str,
        purpose: str,
        observed_at: Optional[datetime] = None,
        point: Optional[Coordinate] = None,
        precision_m: Optional[float] = None,
        tlp: TLP | str = TLP.AMBER,
        metadata: Optional[Mapping[str, Any]] = None,
        evidence_id: str = "",
        now: Optional[datetime] = None,
    ) -> SigintEvent:
        """Valida autorización y devuelve un evento enmascarado.

        :param now: instante de evaluación de la autorización (tests/reloj).
        :raises SensorNotAuthorized: sensor desconocido, revocado, expirado o
            fuera de misión.
        :raises SigintPolicyViolation: metadatos con contenido privado.
        """
        kind = ObservableType(
            observable_type.value
            if isinstance(observable_type, ObservableType)
            else str(observable_type)
        )
        sensor = self.registry.assert_authorized(
            sensor_id, mission_id=mission_id, purpose=purpose, now=now or self.now_fn()
        )
        safe_metadata = dict(metadata or {})
        _assert_safe_metadata(safe_metadata)

        if kind is ObservableType.COORDINATE:
            if point is None:
                match = _COORD.match(value or "")
                if not match:
                    raise ValueError(
                        "COORDINATE requiere point o el formato 'lat,lon'."
                    )
                point = Coordinate(float(match.group(1)), float(match.group(2)))
            if precision_m is None:
                precision_m = sensor.location_precision_m
            canonical_value = f"{point.lat:.5f},{point.lon:.5f}"
        else:
            if not (value or "").strip():
                raise ValueError("El selector no puede estar vacío.")
            canonical_value = value.strip()
            if precision_m is None:
                precision_m = sensor.location_precision_m if point else None

        if precision_m is not None and precision_m < 0:
            raise ValueError("precision_m no puede ser negativa.")

        pseudonym = self.pseudonymizer.pseudonymize(canonical_value, kind=kind.value)
        effective_tlp = most_restrictive([coerce_tlp(sensor.tlp), coerce_tlp(tlp)])
        event = SigintEvent(
            event_id=str(uuid.uuid4()),
            sensor_id=sensor.sensor_id,
            observable_type=kind,
            observed_at=observed_at or datetime.now(tz=timezone.utc),
            mission_id=mission_id,
            purpose=purpose,
            tlp=effective_tlp,
            masked_value=pseudonym.masked,
            token=pseudonym.token,
            precision_m=precision_m,
            point=point,
            evidence_id=evidence_id,
            metadata=safe_metadata,
            retention_days=sensor.retention_days,
        )
        return event


__all__ = ["SigintNormalizer"]
