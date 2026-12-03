"""Gobierno de datos OSINT Nexus (v3.2).

Autorizado por ``.factory/SPEC.md`` REQ-11 y ``.factory/ARCHITECTURE.md`` §3/§6.

Este paquete implementa controles *puros* (sin acceso a red ni base de datos)
para que puedan reutilizarse desde la API, los workers y los tests:

- :mod:`app.services.governance.tlp` — lattice TLP y clearance.
- :mod:`app.services.governance.pseudonymization` — hashing con clave y máscaras.
- :mod:`app.services.governance.retention` — políticas de retención y borrado.
- :mod:`app.services.governance.purpose` — vinculación misión/finalidad/base legal.
"""

from app.services.governance.purpose import PurposeContext, PurposeError
from app.services.governance.pseudonymization import (
    Pseudonymizer,
    mask_selector,
    require_key,
)
from app.services.governance.retention import (
    DeletionPlan,
    RetentionDecision,
    RetentionPolicy,
)
from app.services.governance.tlp import TLP, can_read, most_restrictive

__all__ = [
    "DeletionPlan",
    "Pseudonymizer",
    "PurposeContext",
    "PurposeError",
    "RetentionDecision",
    "RetentionPolicy",
    "TLP",
    "can_read",
    "mask_selector",
    "most_restrictive",
    "require_key",
]
