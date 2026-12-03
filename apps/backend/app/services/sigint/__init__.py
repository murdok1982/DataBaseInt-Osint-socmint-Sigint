"""SIGINT restringido (v3.2).

Este paquete **no** implementa interceptación, descifrado, captura clandestina ni
seguimiento no autorizado. Solo modela telemetría obtenida legalmente de
sensores propios/autorizados o conjuntos sintéticos de prueba.
"""

from app.services.sigint.correlation import (
    SigintCluster,
    correlate_sigint,
)
from app.services.sigint.models import (
    Coordinate,
    ObservableType,
    Sensor,
    SigintEvent,
    SigintPolicyViolation,
    SensorNotAuthorized,
)
from app.services.sigint.normalizer import SigintNormalizer
from app.services.sigint.policy import AccessPolicyEngine
from app.services.sigint.registry import SensorRegistry
from app.services.sigint.synthetic import synthetic_events

__all__ = [
    "AccessPolicyEngine",
    "Coordinate",
    "ObservableType",
    "Sensor",
    "SensorNotAuthorized",
    "SensorRegistry",
    "SigintCluster",
    "SigintEvent",
    "SigintNormalizer",
    "SigintPolicyViolation",
    "correlate_sigint",
    "synthetic_events",
]
