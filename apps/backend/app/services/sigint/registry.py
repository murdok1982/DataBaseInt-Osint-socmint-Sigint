"""Registro y autorización de sensores SIGINT."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.services.sigint.models import Sensor, SensorNotAuthorized


class SensorRegistry:
    """Registro de sensores con autorización explícita y revocación."""

    def __init__(self) -> None:
        self._sensors: dict[str, Sensor] = {}

    def register(self, sensor: Sensor) -> Sensor:
        if sensor.sensor_id in self._sensors:
            raise ValueError(f"Sensor duplicado: {sensor.sensor_id}")
        self._sensors[sensor.sensor_id] = sensor
        return sensor

    def get(self, sensor_id: str) -> Sensor | None:
        return self._sensors.get(sensor_id)

    def list(self, *, authorized_only: bool = False) -> list[Sensor]:
        items = list(self._sensors.values())
        if authorized_only:
            items = [sensor for sensor in items if sensor.authorized and not sensor.revoked]
        return sorted(items, key=lambda sensor: sensor.sensor_id)

    def revoke(self, sensor_id: str, *, reason: str = "") -> Sensor:
        sensor = self.get(sensor_id)
        if sensor is None:
            raise SensorNotAuthorized(f"Sensor desconocido: {sensor_id}")
        sensor.revoked = True
        sensor.authorized = False
        sensor.purpose = (sensor.purpose + f" | revocado: {reason}").strip(" |")
        return sensor

    def authorize(
        self,
        sensor_id: str,
        *,
        mission_id: str,
        now: Optional[datetime] = None,
    ) -> Sensor:
        """Autoriza un sensor para una misión (sin ampliar su vigencia)."""
        sensor = self.get(sensor_id)
        if sensor is None:
            raise SensorNotAuthorized(f"Sensor desconocido: {sensor_id}")
        if not sensor.active(now):
            raise SensorNotAuthorized("El sensor no está vigente o está revocado.")
        if mission_id not in sensor.mission_ids:
            raise SensorNotAuthorized(
                f"El sensor {sensor_id} no está autorizado para la misión {mission_id}."
            )
        return sensor

    def assert_authorized(
        self,
        sensor_id: str,
        *,
        mission_id: str,
        purpose: str,
        now: Optional[datetime] = None,
    ) -> Sensor:
        """Falla de forma cerrada si falta autorización, vigencia o finalidad."""
        if len((purpose or "").strip()) < 10:
            raise SensorNotAuthorized(
                "La finalidad es obligatoria y debe describirse (mínimo 10 caracteres)."
            )
        sensor = self.authorize(sensor_id, mission_id=mission_id, now=now)
        if len((sensor.purpose or "").strip()) < 10:
            raise SensorNotAuthorized("El sensor no tiene finalidad documentada.")
        return sensor

    def __len__(self) -> int:
        return len(self._sensors)


__all__ = ["SensorRegistry"]
