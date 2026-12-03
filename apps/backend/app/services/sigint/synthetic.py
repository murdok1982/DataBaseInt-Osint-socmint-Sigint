"""Generador de telemetría sintética para pruebas de correlación."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from app.services.governance.tlp import TLP
from app.services.sigint.models import Coordinate, ObservableType, Sensor, SigintEvent
from app.services.sigint.normalizer import SigintNormalizer
from app.services.sigint.registry import SensorRegistry


def synthetic_sensor(
    sensor_id: str = "SEN-SYN-001",
    *,
    mission_ids: tuple[str, ...] = ("m-synthetic",),
    now: Optional[datetime] = None,
) -> Sensor:
    """Sensor ficticio propiedad del laboratorio de pruebas."""
    current = now or datetime.now(tz=timezone.utc)
    return Sensor(
        sensor_id=sensor_id,
        name="Sensor sintético de laboratorio",
        owner="OSINT Nexus QA",
        sensor_type="OWN",
        authorized=True,
        purpose="Validar correlación temporal y espacial con datos sintéticos",
        lawful_basis="Entorno de pruebas sin datos personales reales",
        mission_ids=mission_ids,
        valid_from=current - timedelta(days=1),
        valid_until=current + timedelta(days=30),
        tlp=TLP.AMBER,
        retention_days=30,
        location_precision_m=50.0,
    )


def synthetic_events(
    registry: SensorRegistry,
    normalizer: SigintNormalizer,
    *,
    count: int,
    mission_id: str = "m-synthetic",
    purpose: str = "Validar correlación con datos sintéticos",
    start: Optional[datetime] = None,
    interval_seconds: float = 30.0,
    base_lat: float = 40.4168,
    base_lon: float = -3.7038,
    sensor_id: str = "SEN-SYN-001",
    observable_value: str = "310150123456789",
) -> list[SigintEvent]:
    """Genera ``count`` eventos sintéticos del **mismo** IMSI alrededor de un punto."""
    if count < 1:
        raise ValueError("count debe ser >= 1.")
    sensor = registry.get(sensor_id)
    if sensor is None:
        raise ValueError(f"Sensor sintético no registrado: {sensor_id}")
    base_time = start or datetime.now(tz=timezone.utc)
    events: list[SigintEvent] = []
    for index in range(count):
        offset = (index % 3) * 0.0001
        events.append(
            normalizer.normalize(
                sensor_id=sensor.sensor_id,
                observable_type=ObservableType.IMSI,
                value=observable_value,
                mission_id=mission_id,
                purpose=purpose,
                observed_at=base_time + timedelta(seconds=index * interval_seconds),
                point=Coordinate(base_lat + offset, base_lon + offset),
                precision_m=sensor.location_precision_m,
                metadata={"synthetic": True, "sequence": index},
                evidence_id=f"syn-evd-{index:04d}",
                now=base_time,
            )
        )
    return events


__all__ = ["synthetic_events", "synthetic_sensor"]
