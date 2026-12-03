"""Políticas de retención y plan de borrado seguro.

No se ejecuta ningún borrado físico desde este módulo: produce una **decisión**
y un **plan** que un operador autorizado debe aprobar. El borrado de datos
personales exige base jurídica y revisión humana (``.factory/SPEC.md`` §1.2).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Iterable, Optional

from app.services.governance.tlp import TLP, coerce_tlp


class RetentionAction(str, Enum):
    KEEP = "KEEP"
    REVIEW = "REVIEW"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True)
class RetentionPolicy:
    """Política de retención por tipo de evidencia."""

    name: str
    days: int
    legal_basis: str
    applies_to: tuple[str, ...] = ("ORIGINAL", "METADATA", "EXTRACTION")
    max_tlp: TLP = TLP.RED
    requires_legal_review: bool = True

    def __post_init__(self) -> None:
        if self.days < 0:
            raise ValueError("La retención no puede ser negativa.")
        if not self.name.strip():
            raise ValueError("La política necesita un nombre.")
        if not self.legal_basis.strip():
            raise ValueError("La política necesita base jurídica documentada.")
        coerce_tlp(self.max_tlp)

    def due_at(self, captured_at: datetime) -> datetime:
        """Fecha en la que la evidencia pasa a revisión."""
        return _as_utc(captured_at) + timedelta(days=self.days)


@dataclass(frozen=True)
class RetentionDecision:
    """Resultado de evaluar una evidencia frente a una política."""

    action: RetentionAction
    due_at: datetime
    policy: str
    reason: str
    requires_human_approval: bool


@dataclass(frozen=True)
class DeletionPlan:
    """Plan de borrado que **no** se ejecuta automáticamente."""

    evidence_ids: tuple[str, ...]
    policy: str
    legal_basis: str
    overwrite_passes: int = 2
    requires_human_approval: bool = True
    notes: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.overwrite_passes < 1:
            raise ValueError("Se requiere al menos una pasada de sobrescritura.")
        if not self.requires_human_approval:
            raise ValueError(
                "El borrado de evidencia no puede ejecutarse sin aprobación humana."
            )


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def evaluate_retention(
    *,
    captured_at: datetime,
    now: datetime,
    policy: RetentionPolicy,
    evidence_kind: str = "ORIGINAL",
    tlp: TLP | str = TLP.CLEAR,
) -> RetentionDecision:
    """Evalúa si una evidencia debe conservarse, revisarse o expirar.

    * Si el TLP supera el máximo de la política, se fuerza ``REVIEW``.
    * Si ``now`` supera ``captured_at + days``, se marca ``EXPIRED``.
    """
    due = policy.due_at(captured_at)
    current = _as_utc(now)
    classification = coerce_tlp(tlp)
    if evidence_kind not in policy.applies_to:
        return RetentionDecision(
            action=RetentionAction.KEEP,
            due_at=due,
            policy=policy.name,
            reason=f"Tipo {evidence_kind} fuera del ámbito de la política.",
            requires_human_approval=False,
        )
    if classification.value == TLP.RED.value or classification.value == TLP.AMBER_STRICT.value:
        if policy.max_tlp.value == TLP.RED.value and policy.requires_legal_review:
            return RetentionDecision(
                action=RetentionAction.REVIEW,
                due_at=due,
                policy=policy.name,
                reason="TLP alto: la retención exige revisión jurídica documentada.",
                requires_human_approval=True,
            )
    if current >= due:
        return RetentionDecision(
            action=RetentionAction.EXPIRED,
            due_at=due,
            policy=policy.name,
            reason="Plazo de retención cumplido; procede revisión y posible borrado.",
            requires_human_approval=True,
        )
    return RetentionDecision(
        action=RetentionAction.KEEP,
        due_at=due,
        policy=policy.name,
        reason="Dentro del plazo de retención.",
        requires_human_approval=False,
    )


def build_deletion_plan(
    evidence_ids: Iterable[str],
    policy: RetentionPolicy,
    *,
    reviewer_note: str = "",
) -> DeletionPlan:
    """Construye un plan de borrado seguro pendiente de aprobación humana."""
    ids = tuple(dict.fromkeys(str(item) for item in evidence_ids if str(item)))
    if not ids:
        raise ValueError("El plan de borrado requiere al menos una evidencia.")
    notes = [
        "Verificar que no exista una obligación legal de conservación.",
        "Registrar actor, motivo y hash del lote antes de borrar.",
        "Conservar el manifiesto y los hashes; borrar los bytes, no la trazabilidad.",
    ]
    if reviewer_note.strip():
        notes.append(reviewer_note.strip())
    return DeletionPlan(
        evidence_ids=ids,
        policy=policy.name,
        legal_basis=policy.legal_basis,
        notes=tuple(notes),
    )


__all__ = [
    "DeletionPlan",
    "RetentionAction",
    "RetentionDecision",
    "RetentionPolicy",
    "build_deletion_plan",
    "evaluate_retention",
]
