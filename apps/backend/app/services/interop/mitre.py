"""Mapeo a MITRE ATT&CK y capa de ATT&CK Navigator."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

_TECHNIQUE = re.compile(r"^T\d{4}(?:\.\d{3})?$")


class MitreError(ValueError):
    """Identificador ATT&CK inválido."""


@dataclass(frozen=True)
class TechniqueMapping:
    technique_id: str
    tactic: str
    evidence_ids: tuple[str, ...] = ()
    confidence: int = 0
    note: str = ""

    def __post_init__(self) -> None:
        if not _TECHNIQUE.match(self.technique_id or ""):
            raise MitreError(f"Técnica ATT&CK inválida: {self.technique_id!r}")
        if not (self.tactic or "").strip():
            raise MitreError("La táctica es obligatoria.")
        if not 0 <= int(self.confidence) <= 100:
            raise MitreError("confidence debe estar entre 0 y 100.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "techniqueID": self.technique_id,
            "tactic": self.tactic,
            "score": int(self.confidence),
            "comment": self.note,
            "metadata": [{"name": "evidence", "value": ",".join(self.evidence_ids)}],
        }


def attack_navigator_layer(
    techniques: Iterable[TechniqueMapping],
    *,
    name: str = "OSINT Nexus techniques",
    description: str = "Técnicas observadas con evidencia; no atribución.",
) -> dict[str, Any]:
    """Genera una capa compatible con ATT&CK Navigator (JSON)."""
    items = list(techniques)
    return {
        "name": name,
        "versions": {"attack": "16", "navigator": "4.9.0", "layer": "4.5"},
        "domain": "enterprise-attack",
        "description": description,
        "filters": {"platforms": ["Windows", "Linux", "macOS", "Network"]},
        "sorting": 0,
        "layout": {"layout": "side", "showID": True, "showName": True},
        "hideDisabled": False,
        "techniques": [item.to_dict() for item in items],
        "gradient": {
            "colors": ["#f8f9fa", "#fbbf24", "#f87171"],
            "minValue": 0,
            "maxValue": 100,
        },
        "legendItems": [
            {"label": "Confianza derivada de evidencia", "color": "#f87171"},
            {"label": "Sin evidencia suficiente", "color": "#f8f9fa"},
        ],
        "showTacticRowBackground": True,
        "selectTechniquesAcrossTactics": False,
    }


__all__ = ["MitreError", "TechniqueMapping", "attack_navigator_layer"]
