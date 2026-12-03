"""Tests del módulo SIGINT restringido (REQ-08, AC-13, AC-14)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.governance.tlp import TLP
from app.services.sigint.correlation import correlate_sigint
from app.services.sigint.models import (
    Coordinate,
    ObservableType,
    Sensor,
    SensorNotAuthorized,
    SigintPolicyViolation,
)
from app.services.sigint.normalizer import SigintNormalizer
from app.services.sigint.policy import AccessPolicyEngine, SigintAccessDenied
from app.services.sigint.registry import SensorRegistry
from app.services.sigint.synthetic import synthetic_events, synthetic_sensor

KEY = "clave-sigint-sintetica-32-bytes-0123456789"
NOW = datetime(2026, 8, 1, tzinfo=timezone.utc)


def _registry() -> SensorRegistry:
    registry = SensorRegistry()
    registry.register(synthetic_sensor(now=NOW))
    registry.register(
        Sensor(
            sensor_id="SEN-REVOKED",
            name="Sensor revocado",
            owner="QA",
            sensor_type="OWN",
            authorized=False,
            purpose="Prueba de revocación de sensor",
            lawful_basis="Entorno de pruebas",
            mission_ids=("m-synthetic",),
            valid_from=NOW - timedelta(days=1),
            valid_until=NOW + timedelta(days=1),
            revoked=True,
        )
    )
    registry.register(
        Sensor(
            sensor_id="SEN-EXPIRED",
            name="Sensor expirado",
            owner="QA",
            sensor_type="AUTHORIZED",
            authorized=True,
            purpose="Prueba de expiración de sensor",
            lawful_basis="Entorno de pruebas",
            mission_ids=("m-synthetic",),
            valid_from=NOW - timedelta(days=10),
            valid_until=NOW - timedelta(days=1),
        )
    )
    return registry


def test_unauthorized_sensor_is_rejected() -> None:
    registry = _registry()
    normalizer = SigintNormalizer(registry, KEY, now_fn=lambda: NOW)
    with pytest.raises(SensorNotAuthorized):
        normalizer.normalize(
            sensor_id="SEN-UNKNOWN",
            observable_type="IMSI",
            value="310150123456789",
            mission_id="m-synthetic",
            purpose="Prueba de autorización de sensor",
        )
    with pytest.raises(SensorNotAuthorized):
        normalizer.normalize(
            sensor_id="SEN-REVOKED",
            observable_type="IMSI",
            value="310150123456789",
            mission_id="m-synthetic",
            purpose="Prueba de autorización de sensor",
        )
    with pytest.raises(SensorNotAuthorized):
        normalizer.normalize(
            sensor_id="SEN-EXPIRED",
            observable_type="IMSI",
            value="310150123456789",
            mission_id="m-synthetic",
            purpose="Prueba de autorización de sensor",
        )
    with pytest.raises(SensorNotAuthorized):
        normalizer.normalize(
            sensor_id="SEN-SYN-001",
            observable_type="IMSI",
            value="310150123456789",
            mission_id="otra-mision",
            purpose="Prueba de autorización de sensor",
        )


def test_selector_is_masked_and_pseudonymized() -> None:
    registry = _registry()
    normalizer = SigintNormalizer(registry, KEY, now_fn=lambda: NOW)
    event = normalizer.normalize(
        sensor_id="SEN-SYN-001",
        observable_type="MSISDN",
        value="+34600111222",
        mission_id="m-synthetic",
        purpose="Validar enmascarado de selectores",
    )
    payload = event.to_dict()
    assert payload["masked_value"].endswith("1222")
    assert payload["token"].startswith("p1_")
    assert "+34600111222" not in str(payload)
    assert payload["position_is_approximate"] is True


def test_coordinate_requires_precision_and_is_approximate() -> None:
    registry = _registry()
    normalizer = SigintNormalizer(registry, KEY, now_fn=lambda: NOW)
    event = normalizer.normalize(
        sensor_id="SEN-SYN-001",
        observable_type="COORDINATE",
        value="40.4168,-3.7038",
        mission_id="m-synthetic",
        purpose="Validar coordenada sintética",
    )
    assert event.point == Coordinate(40.4168, -3.7038)
    assert event.precision_m == 50.0
    assert event.to_dict()["position_is_approximate"] is True


def test_private_content_is_rejected() -> None:
    registry = _registry()
    normalizer = SigintNormalizer(registry, KEY, now_fn=lambda: NOW)
    with pytest.raises(SigintPolicyViolation):
        normalizer.normalize(
            sensor_id="SEN-SYN-001",
            observable_type="RF_EVENT",
            value="burst-1",
            mission_id="m-synthetic",
            purpose="Prueba de contenido prohibido",
            metadata={"sms_body": "contenido privado"},
        )
    with pytest.raises(SigintPolicyViolation):
        normalizer.normalize(
            sensor_id="SEN-SYN-001",
            observable_type="RF_EVENT",
            value="burst-1",
            mission_id="m-synthetic",
            purpose="Prueba de contenido prohibido",
            metadata={"nested": {"call_audio": "..."}},
        )


def test_synthetic_correlation_is_clustered_but_not_a_trajectory() -> None:
    registry = _registry()
    normalizer = SigintNormalizer(registry, KEY, now_fn=lambda: NOW)
    events = synthetic_events(
        registry,
        normalizer,
        count=4,
        start=NOW,
        interval_seconds=30,
    )
    assert len({event.token for event in events}) == 1
    clusters = correlate_sigint(events, window_seconds=300, max_distance_m=500)
    assert len(clusters) == 1
    payload = clusters[0].to_dict()
    assert payload["exact_position_claimed"] is False
    assert payload["trajectory_inferred"] is False
    assert payload["requires_human_review"] is True
    assert payload["approximate"] is True
    assert payload["center"] is not None
    assert payload["combined_precision_m"] == 200.0
    assert "no representa una posición exacta" in payload["explanation"]


def test_correlation_outside_window_does_not_cluster() -> None:
    registry = _registry()
    normalizer = SigintNormalizer(registry, KEY, now_fn=lambda: NOW)
    events = synthetic_events(
        registry, normalizer, count=3, start=NOW, interval_seconds=600
    )
    clusters = correlate_sigint(events, window_seconds=60, max_distance_m=500)
    assert clusters == []


def test_access_policy_denies_low_clearance() -> None:
    registry = _registry()
    normalizer = SigintNormalizer(registry, KEY, now_fn=lambda: NOW)
    event = normalizer.normalize(
        sensor_id="SEN-SYN-001",
        observable_type="IMSI",
        value="310150123456789",
        mission_id="m-synthetic",
        purpose="Validar política de acceso TLP",
        tlp=TLP.RED,
    )
    policy = AccessPolicyEngine()
    assert policy.can_read("ADMIN", event) is True
    assert policy.can_read("VIEWER", event) is False
    with pytest.raises(SigintAccessDenied):
        policy.require_read("ANALYST", event)
    with pytest.raises(SigintAccessDenied):
        policy.require_export(
            "ANALYST", event, mission_id="m-synthetic", purpose="Exportar informe"
        )
    policy.require_export(
        "ADMIN", event, mission_id="m-synthetic", purpose="Exportar informe autorizado"
    )
