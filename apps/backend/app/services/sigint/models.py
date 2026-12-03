"""Modelos del módulo SIGINT restringido."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Mapping, Optional

from app.services.governance.tlp import TLP, coerce_tlp


class SensorNotAuthorized(PermissionError):
    """El sensor no existe, está revocado, expirado o fuera de misión."""


class SigintPolicyViolation(ValueError):
    """La telemetría incluye campos prohibidos (contenido de comunicaciones)."""


class ObservableType(str, Enum):
    IMSI = "IMSI"
    IMEI = "IMEI"
    ICCID = "ICCID"
    MSISDN = "MSISDN"
    MAC_ADDRESS = "MAC_ADDRESS"
    DEVICE_FINGERPRINT = "DEVICE_FINGERPRINT"
    COORDINATE = "COORDINATE"
    RF_EVENT = "RF_EVENT"
    SENSOR_EVENT = "SENSOR_EVENT"


#: Campos que jamás se aceptan: implican interceptación o contenido privado.
FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "content",
        "body",
        "sms_body",
        "call_audio",
        "audio",
        "transcript",
        "decrypted",
        "plaintext",
        "intercept",
        "interception",
        "message_text",
        "payload_content",
        "private_key",
        "sim_key",
        "ki",
        "opc",
    }
)


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


@dataclass(frozen=True)
class Coordinate:
    lat: float
    lon: float

    def __post_init__(self) -> None:
        if not -90.0 <= float(self.lat) <= 90.0:
            raise ValueError("lat fuera de rango.")
        if not -180.0 <= float(self.lon) <= 180.0:
            raise ValueError("lon fuera de rango.")

    def to_dict(self) -> dict[str, float]:
        return {"lat": self.lat, "lon": self.lon}


@dataclass
class Sensor:
    """Sensor propio o autorizado, con finalidad y vigencia."""

    sensor_id: str
    name: str
    owner: str
    sensor_type: str
    authorized: bool
    purpose: str
    lawful_basis: str
    mission_ids: tuple[str, ...]
    valid_from: datetime
    valid_until: datetime
    tlp: TLP = TLP.AMBER
    retention_days: int = 90
    location_precision_m: float = 100.0
    revoked: bool = False

    def __post_init__(self) -> None:
        if not (self.sensor_id or "").strip():
            raise ValueError("sensor_id es obligatorio.")
        if not (self.owner or "").strip():
            raise ValueError("El titular del sensor es obligatorio.")
        if self.sensor_type not in {"OWN", "AUTHORIZED"}:
            raise ValueError("sensor_type debe ser OWN o AUTHORIZED.")
        if len((self.purpose or "").strip()) < 10:
            raise ValueError("La finalidad del sensor es obligatoria.")
        if len((self.lawful_basis or "").strip()) < 5:
            raise ValueError("La base jurídica del sensor es obligatoria.")
        if not self.mission_ids:
            raise ValueError("El sensor debe estar asociado a misiones.")
        if self.valid_until <= self.valid_from:
            raise ValueError("valid_until debe ser posterior a valid_from.")
        if int(self.retention_days) < 1:
            raise ValueError("retention_days debe ser >= 1.")
        coerce_tlp(self.tlp)

    def active(self, now: Optional[datetime] = None) -> bool:
        current = _as_utc(now or _utc_now())
        return (
            self.authorized
            and not self.revoked
            and _as_utc(self.valid_from) <= current <= _as_utc(self.valid_until)
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "name": self.name,
            "owner": self.owner,
            "sensor_type": self.sensor_type,
            "authorized": self.authorized,
            "purpose": self.purpose,
            "lawful_basis": self.lawful_basis,
            "mission_ids": list(self.mission_ids),
            "valid_from": _as_utc(self.valid_from).isoformat(),
            "valid_until": _as_utc(self.valid_until).isoformat(),
            "tlp": coerce_tlp(self.tlp).value,
            "retention_days": self.retention_days,
            "revoked": self.revoked,
        }


@dataclass(frozen=True)
class SigintEvent:
    """Evento SIGINT normalizado; nunca contiene el selector en claro."""

    event_id: str
    sensor_id: str
    observable_type: ObservableType
    observed_at: datetime
    mission_id: str
    purpose: str
    tlp: TLP
    masked_value: str
    token: str
    precision_m: Optional[float] = None
    point: Optional[Coordinate] = None
    evidence_id: str = ""
    metadata: Mapping[str, Any] = field(default_factory=dict)
    retention_days: int = 90

    def __post_init__(self) -> None:
        if not (self.event_id or "").strip():
            raise ValueError("event_id es obligatorio.")
        if not (self.sensor_id or "").strip():
            raise ValueError("sensor_id es obligatorio.")
        if not (self.mission_id or "").strip():
            raise ValueError("mission_id es obligatorio.")
        if not self.token.startswith("p1_"):
            raise ValueError("Token de pseudonimización inválido.")
        if self.precision_m is not None and self.precision_m < 0:
            raise ValueError("precision_m no puede ser negativa.")
        coerce_tlp(self.tlp)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "sensor_id": self.sensor_id,
            "observable_type": self.observable_type.value,
            "observed_at": _as_utc(self.observed_at).isoformat(),
            "mission_id": self.mission_id,
            "purpose": self.purpose,
            "tlp": coerce_tlp(self.tlp).value,
            "masked_value": self.masked_value,
            "token": self.token,
            "precision_m": self.precision_m,
            "point": self.point.to_dict() if self.point else None,
            "evidence_id": self.evidence_id,
            "metadata": dict(self.metadata),
            "retention_days": self.retention_days,
            "position_is_approximate": True,
        }


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


__all__ = [
    "Coordinate",
    "FORBIDDEN_METADATA_KEYS",
    "ObservableType",
    "Sensor",
    "SensorNotAuthorized",
    "SigintEvent",
    "SigintPolicyViolation",
]
