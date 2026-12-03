"""Policy engine de acceso a telemetría SIGINT (fail-closed)."""

from __future__ import annotations

from typing import Any

from app.services.governance.tlp import TLP, can_read, clearance_for_role
from app.services.sigint.models import SigintEvent


class SigintAccessDenied(PermissionError):
    """El rol o la misión no permiten acceder al evento."""


class AccessPolicyEngine:
    """Decide lectura y exportación con clearance + misión + finalidad."""

    def can_read(self, role: str, event: SigintEvent) -> bool:
        return can_read(clearance_for_role(role), event.tlp)

    def require_read(self, role: str, event: SigintEvent) -> SigintEvent:
        if not self.can_read(role, event):
            raise SigintAccessDenied(
                f"El rol {role} no tiene clearance para {event.tlp.value}."
            )
        return event

    def require_export(
        self, role: str, event: SigintEvent, *, mission_id: str, purpose: str
    ) -> None:
        """La exportación exige rol suficiente, misión correcta y finalidad."""
        self.require_read(role, event)
        if event.mission_id != mission_id:
            raise SigintAccessDenied("El evento no pertenece a la misión indicada.")
        if len((purpose or "").strip()) < 10:
            raise SigintAccessDenied("La exportación exige finalidad documentada.")
        if event.tlp in {TLP.RED, TLP.AMBER_STRICT} and role.strip().upper() != "ADMIN":
            raise SigintAccessDenied(
                "La exportación de TLP:RED/AMBER+STRICT requiere ADMIN."
            )

    def redact(self, event: SigintEvent) -> dict[str, Any]:
        """Vista segura para UI: máscara y token, nunca el valor original."""
        payload = event.to_dict()
        payload.pop("metadata", None)
        return payload


__all__ = ["AccessPolicyEngine", "SigintAccessDenied"]
