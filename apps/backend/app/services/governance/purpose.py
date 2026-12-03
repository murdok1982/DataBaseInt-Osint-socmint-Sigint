"""Vinculación de propósito, misión y base jurídica.

``purpose limitation`` es un control obligatorio: ninguna ingesta HUMINT o
SIGINT debe ejecutarse sin una misión autorizada, una finalidad declarada y una
base jurídica documentada. El módulo es fail-closed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from app.services.governance.tlp import TLP, coerce_tlp


class PurposeError(ValueError):
    """Falta propósito, misión o base jurídica."""


@dataclass(frozen=True)
class PurposeContext:
    """Contexto no repudiable de una acción de tratamiento de datos."""

    mission_id: str
    purpose: str
    legal_basis: str
    operator_id: str
    tlp: TLP = TLP.AMBER
    authorized_from: Optional[datetime] = None
    authorized_until: Optional[datetime] = None

    def __post_init__(self) -> None:
        if not (self.mission_id or "").strip():
            raise PurposeError("mission_id es obligatorio.")
        if len((self.purpose or "").strip()) < 10:
            raise PurposeError(
                "La finalidad debe describirse con al menos 10 caracteres."
            )
        if len((self.legal_basis or "").strip()) < 5:
            raise PurposeError("La base jurídica debe estar documentada.")
        if not (self.operator_id or "").strip():
            raise PurposeError("operator_id es obligatorio (identidad no repudiable).")
        coerce_tlp(self.tlp)
        if (
            self.authorized_from
            and self.authorized_until
            and self.authorized_until <= self.authorized_from
        ):
            raise PurposeError("La autorización termina antes de empezar.")

    def assert_active(self, now: Optional[datetime] = None) -> None:
        """Comprueba que la autorización está vigente."""
        current = now or datetime.now(tz=timezone.utc)
        if self.authorized_from and current < _as_utc(self.authorized_from):
            raise PurposeError("La misión aún no está autorizada.")
        if self.authorized_until and current > _as_utc(self.authorized_until):
            raise PurposeError("La autorización de la misión ha expirado.")

    def assert_covers(self, mission_id: str) -> None:
        """Comprueba que la acción pertenece a la misión declarada."""
        if (mission_id or "").strip() != self.mission_id:
            raise PurposeError(
                "La acción pertenece a otra misión; no se permite ampliar el alcance."
            )

    def to_audit(self) -> dict[str, str]:
        """Representación segura para la bitácora (sin datos personales)."""
        return {
            "mission_id": self.mission_id,
            "purpose": self.purpose,
            "legal_basis": self.legal_basis,
            "operator_id": self.operator_id,
            "tlp": coerce_tlp(self.tlp).value,
        }


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


__all__ = ["PurposeContext", "PurposeError"]
