"""Señales y normalización para Entity Resolution."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Mapping, Optional


class SignalType(str, Enum):
    DETERMINISTIC = "DETERMINISTIC"
    PROBABILISTIC = "PROBABILISTIC"
    TEMPORAL = "TEMPORAL"
    CONTEXTUAL = "CONTEXTUAL"
    GRAPH = "GRAPH"


#: Peso máximo por tipo de señal. Un alias compartido nunca domina.
MAX_WEIGHT_BY_TYPE: dict[SignalType, float] = {
    SignalType.DETERMINISTIC: 0.90,
    SignalType.PROBABILISTIC: 0.55,
    SignalType.TEMPORAL: 0.15,
    SignalType.CONTEXTUAL: 0.25,
    SignalType.GRAPH: 0.30,
}

#: Identificadores únicos que pueden considerarse deterministas.
STRONG_SELECTORS = frozenset(
    {"passport", "national_id", "tax_id", "iban", "imei", "imsi", "iccid", "msisdn"}
)


def _strip_accents(value: str) -> str:
    return "".join(
        char
        for char in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(char)
    )


def normalize_alias(value: str) -> str:
    """Normaliza un alias sin asumir que identifica a una persona."""
    return re.sub(r"\s+", " ", _strip_accents(value or "").strip().lower())


def normalize_name(value: str) -> str:
    """Nombre normalizado para comparación probabilística."""
    tokens = re.findall(r"[a-z0-9]+", normalize_alias(value))
    return " ".join(sorted(tokens))


def normalize_email(value: str) -> str:
    return (value or "").strip().lower()


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if not digits:
        return ""
    return f"+{digits}" if (value or "").strip().startswith("+") else digits


def normalize_domain(value: str) -> str:
    text = (value or "").strip().lower().rstrip(".")
    return text.removeprefix("www.")


def selector_token(kind: str, value: str) -> str:
    """Token canónico ``kind:valor`` para comparar selectores."""
    normalized_kind = kind.strip().lower().replace("-", "_")
    normalized_value = {
        "email": normalize_email,
        "phone": normalize_phone,
        "msisdn": normalize_phone,
        "domain": normalize_domain,
        "alias": normalize_alias,
        "name": normalize_name,
    }.get(normalized_kind, lambda item: item.strip().lower())(value)
    return f"{normalized_kind}:{normalized_value}"


@dataclass(frozen=True)
class EntitySnapshot:
    """Vista mínima de una entidad para el motor de resolución."""

    entity_id: str
    names: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()
    selectors: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    attributes: Mapping[str, Any] = field(default_factory=dict)
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    neighbor_ids: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not (self.entity_id or "").strip():
            raise ValueError("entity_id es obligatorio.")
        if (
            self.valid_from
            and self.valid_until
            and self.valid_until <= self.valid_from
        ):
            raise ValueError("valid_until debe ser posterior a valid_from.")

    @property
    def selector_set(self) -> frozenset[str]:
        tokens: set[str] = set()
        for kind, values in self.selectors.items():
            for value in values:
                token = selector_token(kind, str(value))
                if token.split(":", 1)[1]:
                    tokens.add(token)
        return frozenset(tokens)

    @property
    def alias_set(self) -> frozenset[str]:
        return frozenset(normalize_alias(item) for item in self.aliases if item)


@dataclass(frozen=True)
class Signal:
    """Señal individual con su peso, evidencia y explicación."""

    signal_type: SignalType
    name: str
    weight: float
    matched: bool
    rationale: str
    evidence_ids: tuple[str, ...] = ()
    contradiction: bool = False

    def __post_init__(self) -> None:
        if not (self.name or "").strip():
            raise ValueError("La señal necesita nombre.")
        if not 0.0 <= float(self.weight) <= MAX_WEIGHT_BY_TYPE[self.signal_type]:
            raise ValueError(
                f"Peso {self.weight} fuera del máximo de {self.signal_type.value}."
            )
        if self.matched and not self.rationale.strip():
            raise ValueError("Una señal activa necesita explicación.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.signal_type.value,
            "name": self.name,
            "weight": self.weight,
            "matched": self.matched,
            "rationale": self.rationale,
            "evidence_ids": list(self.evidence_ids),
            "contradiction": self.contradiction,
        }


__all__ = [
    "EntitySnapshot",
    "MAX_WEIGHT_BY_TYPE",
    "STRONG_SELECTORS",
    "Signal",
    "SignalType",
    "normalize_alias",
    "normalize_domain",
    "normalize_email",
    "normalize_name",
    "normalize_phone",
    "selector_token",
]
