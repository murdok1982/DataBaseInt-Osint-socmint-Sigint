"""Lattice TLP 2.0 (FIRST) y clearances de rol.

Regla normativa (``.factory/SPEC.md`` REQ-11):

* la clasificación de un resultado **nunca** puede ser menos restrictiva que la
  de sus evidencias de origen;
* un actor solo puede leer un dato si su clearance es igual o superior.

El orden es deliberadamente explícito y cerrado: ``TLP:AMBER+STRICT`` es más
restrictivo que ``TLP:AMBER`` y menos que ``TLP:RED``. No se aceptan cadenas
arbitrarias.
"""

from __future__ import annotations

from enum import Enum
from typing import Iterable


class TLP(str, Enum):
    """Marcas TLP 2.0 admitidas por el contrato."""

    CLEAR = "TLP:CLEAR"
    GREEN = "TLP:GREEN"
    AMBER = "TLP:AMBER"
    AMBER_STRICT = "TLP:AMBER+STRICT"
    RED = "TLP:RED"


#: Ranking de restricción (a mayor número, más restrictivo).
TLP_RANK: dict[TLP, int] = {
    TLP.CLEAR: 0,
    TLP.GREEN: 1,
    TLP.AMBER: 2,
    TLP.AMBER_STRICT: 3,
    TLP.RED: 4,
}

#: Clearance máximo por rol humano (SPEC-04 + ``app.api.v1.v31``).
ROLE_CLEARANCE: dict[str, TLP] = {
    "VIEWER": TLP.GREEN,
    "ANALYST": TLP.AMBER,
    "ADMIN": TLP.RED,
    "SYSTEM": TLP.RED,
}


class TLPViolation(ValueError):
    """El resultado intentaba degradar la clasificación de sus evidencias."""


def coerce_tlp(value: TLP | str) -> TLP:
    """Convierte un valor del contrato a :class:`TLP` o falla de forma cerrada."""
    if isinstance(value, TLP):
        return value
    try:
        return TLP(str(value).strip().upper())
    except ValueError as exc:  # pragma: no cover - mensaje estable
        raise ValueError(f"TLP desconocido: {value!r}") from exc


def most_restrictive(values: Iterable[TLP | str]) -> TLP:
    """Devuelve la marca TLP más restrictiva de ``values``.

    :raises ValueError: si la secuencia está vacía.
    """
    items = [coerce_tlp(value) for value in values]
    if not items:
        raise ValueError("Se requiere al menos una marca TLP.")
    return max(items, key=lambda item: TLP_RANK[item])


def can_read(clearance: TLP | str, classification: TLP | str) -> bool:
    """``True`` si ``clearance`` permite leer ``classification``."""
    return TLP_RANK[coerce_tlp(clearance)] >= TLP_RANK[coerce_tlp(classification)]


def clearance_for_role(role: str) -> TLP:
    """Clearance máximo de un rol humano; ``VIEWER`` por defecto (fail-closed)."""
    return ROLE_CLEARANCE.get((role or "").strip().upper(), TLP.GREEN)


def enforce_result_tlp(
    evidence_tlps: Iterable[TLP | str], declared: TLP | str
) -> TLP:
    """Valida que el resultado no sea menos restrictivo que sus evidencias.

    :returns: la marca declarada, si es válida.
    :raises TLPViolation: si ``declared`` es menos restrictiva.
    """
    items = [coerce_tlp(value) for value in evidence_tlps]
    minimum = most_restrictive(items) if items else coerce_tlp(declared)
    declared_tlp = coerce_tlp(declared)
    if TLP_RANK[declared_tlp] < TLP_RANK[minimum]:
        raise TLPViolation(
            f"El resultado {declared_tlp.value} es menos restrictivo que sus "
            f"evidencias ({minimum.value})."
        )
    return declared_tlp


__all__ = [
    "ROLE_CLEARANCE",
    "TLP",
    "TLP_RANK",
    "TLPViolation",
    "can_read",
    "clearance_for_role",
    "coerce_tlp",
    "enforce_result_tlp",
    "most_restrictive",
]
