"""Máquina de estados de misión (DIRECTOR_CELL).

Estados: ``DRAFT → APPROVED → ACTIVE → PAUSED → COMPLETED → ARCHIVED`` y
``CANCELLED`` desde cualquier estado no terminal. Las transiciones inválidas se
rechazan con :class:`InvalidTransition`; no hay transiciones “de conveniencia”.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from app.services.governance.tlp import TLP, coerce_tlp


class MissionState(str, Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    ARCHIVED = "ARCHIVED"


#: Transiciones permitidas. ``ARCHIVED`` es terminal.
ALLOWED_TRANSITIONS: dict[MissionState, frozenset[MissionState]] = {
    MissionState.DRAFT: frozenset({MissionState.APPROVED, MissionState.CANCELLED}),
    MissionState.APPROVED: frozenset({MissionState.ACTIVE, MissionState.CANCELLED}),
    MissionState.ACTIVE: frozenset(
        {MissionState.PAUSED, MissionState.COMPLETED, MissionState.CANCELLED}
    ),
    MissionState.PAUSED: frozenset({MissionState.ACTIVE, MissionState.CANCELLED}),
    MissionState.COMPLETED: frozenset({MissionState.ARCHIVED}),
    MissionState.CANCELLED: frozenset({MissionState.ARCHIVED}),
    MissionState.ARCHIVED: frozenset(),
}


class InvalidTransition(ValueError):
    """La transición solicitada no está permitida por la máquina de estados."""


@dataclass(frozen=True)
class TransitionEvent:
    """Auditoría de una transición."""

    from_state: MissionState
    to_state: MissionState
    actor: str
    reason: str
    at: datetime

    def to_dict(self) -> dict[str, str]:
        return {
            "from": self.from_state.value,
            "to": self.to_state.value,
            "actor": self.actor,
            "reason": self.reason,
            "at": self.at.astimezone(timezone.utc).isoformat(),
        }


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


@dataclass
class Mission:
    """Misión de inteligencia con propósito y base jurídica."""

    mission_id: str
    name: str
    purpose: str
    legal_basis: str
    created_by: str
    tlp: TLP = TLP.AMBER
    state: MissionState = MissionState.DRAFT
    priority: int = 3
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    pir: list[str] = field(default_factory=list)
    eei: list[str] = field(default_factory=list)
    history: list[TransitionEvent] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not (self.mission_id or "").strip():
            raise ValueError("mission_id es obligatorio.")
        if not (self.name or "").strip():
            raise ValueError("El nombre de la misión es obligatorio.")
        if len((self.purpose or "").strip()) < 10:
            raise ValueError("La finalidad debe describirse (mínimo 10 caracteres).")
        if len((self.legal_basis or "").strip()) < 5:
            raise ValueError("La base jurídica es obligatoria.")
        if not (self.created_by or "").strip():
            raise ValueError("created_by es obligatorio.")
        if not 1 <= int(self.priority) <= 5:
            raise ValueError("priority debe estar entre 1 y 5.")
        coerce_tlp(self.tlp)

    def transition(
        self,
        target: MissionState | str,
        *,
        actor: str,
        reason: str,
        now: Optional[datetime] = None,
    ) -> MissionState:
        """Aplica una transición válida y registra el evento.

        :raises InvalidTransition: si el estado destino no es alcanzable.
        """
        destination = MissionState(target.value if isinstance(target, MissionState) else str(target))
        if destination not in ALLOWED_TRANSITIONS[self.state]:
            raise InvalidTransition(
                f"Transición no permitida: {self.state.value} → {destination.value}."
            )
        if not (actor or "").strip():
            raise InvalidTransition("Toda transición requiere un actor identificado.")
        if len((reason or "").strip()) < 5:
            raise InvalidTransition("Toda transición requiere un motivo documentado.")
        event = TransitionEvent(
            from_state=self.state,
            to_state=destination,
            actor=actor.strip(),
            reason=reason.strip(),
            at=now or _utc_now(),
        )
        self.state = destination
        self.updated_at = event.at
        self.history.append(event)
        return self.state

    @property
    def is_terminal(self) -> bool:
        return self.state is MissionState.ARCHIVED

    @property
    def is_active(self) -> bool:
        return self.state is MissionState.ACTIVE

    def to_dict(self) -> dict[str, Any]:
        return {
            "mission_id": self.mission_id,
            "name": self.name,
            "purpose": self.purpose,
            "legal_basis": self.legal_basis,
            "created_by": self.created_by,
            "tlp": coerce_tlp(self.tlp).value,
            "state": self.state.value,
            "priority": self.priority,
            "created_at": self.created_at.astimezone(timezone.utc).isoformat(),
            "updated_at": self.updated_at.astimezone(timezone.utc).isoformat(),
            "pir": list(self.pir),
            "eei": list(self.eei),
            "history": [event.to_dict() for event in self.history],
        }


__all__ = [
    "ALLOWED_TRANSITIONS",
    "InvalidTransition",
    "Mission",
    "MissionState",
    "TransitionEvent",
]
