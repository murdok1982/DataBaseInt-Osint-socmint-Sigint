"""Entity Resolution v4 (v3.2).

Una coincidencia **no** es una identidad confirmada. El motor emite:

* ``NO_MATCH`` — no hay señales suficientes;
* ``NEEDS_REVIEW`` — señales débiles o contradictorias;
* ``PROPOSE_MERGE`` — propuesta explicable que **siempre** requiere revisión.

Nunca existe ``MERGE`` automático.
"""

from app.services.entity_resolution.resolver import (
    ResolutionDecision,
    ResolutionProposal,
    resolve,
)
from app.services.entity_resolution.signals import (
    EntitySnapshot,
    Signal,
    SignalType,
    normalize_alias,
    normalize_email,
    normalize_name,
    normalize_phone,
)

__all__ = [
    "EntitySnapshot",
    "ResolutionDecision",
    "ResolutionProposal",
    "Signal",
    "SignalType",
    "normalize_alias",
    "normalize_email",
    "normalize_name",
    "normalize_phone",
    "resolve",
]
