"""Exportador STIX 2.1 determinista.

No inventa objetos: cada entidad declara su tipo y cada relación sus extremos.
Los IDs se derivan con UUIDv5 para que el mismo grafo produzca el mismo bundle.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Optional

from app.services.governance.tlp import TLP, coerce_tlp

_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)

#: Tipos de entidad OSINT Nexus → tipos STIX 2.1 admitidos.
STIX_TYPE_MAP: dict[str, str] = {
    "Person": "identity",
    "Organization": "identity",
    "CyberAsset": "infrastructure",
    "Infrastructure": "infrastructure",
    "Location": "location",
    "Event": "event",
    "Account": "user-account",
    "Device": "infrastructure",
    "IntelligenceReport": "report",
    "Observable": "observed-data",
    "Indicator": "indicator",
    "Malware": "malware",
    "ThreatActor": "threat-actor",
    "Campaign": "campaign",
    "Tool": "tool",
}


class StixError(ValueError):
    """Entidad o relación STIX inválida."""


def _utc(value: Optional[datetime]) -> datetime:
    if value is None:
        return _EPOCH
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _stix_time(value: Optional[datetime]) -> str:
    return _utc(value).isoformat().replace("+00:00", "Z")


def _stix_id(object_type: str, key: str) -> str:
    return f"{object_type}--{uuid.uuid5(_NAMESPACE, f'osint-nexus:{key}')}"


def _marking_id(tlp: TLP) -> str:
    return _stix_id("marking-definition", f"tlp:{tlp.value}")


@dataclass(frozen=True)
class StixEntity:
    entity_id: str
    entity_type: str
    name: str
    tlp: TLP = TLP.AMBER
    confidence: int = 0
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    aliases: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    description: str = ""

    def __post_init__(self) -> None:
        if not (self.entity_id or "").strip():
            raise StixError("entity_id es obligatorio.")
        if self.entity_type not in STIX_TYPE_MAP:
            raise StixError(f"Tipo de entidad no soportado: {self.entity_type}")
        if not (self.name or "").strip():
            raise StixError("El nombre STIX es obligatorio.")
        if not 0 <= int(self.confidence) <= 100:
            raise StixError("confidence debe estar entre 0 y 100.")
        coerce_tlp(self.tlp)

    @property
    def stix_type(self) -> str:
        return STIX_TYPE_MAP[self.entity_type]

    @property
    def stix_id(self) -> str:
        return _stix_id(self.stix_type, self.entity_id)

    def to_stix(self) -> dict[str, Any]:
        created = _stix_time(self.valid_from)
        obj: dict[str, Any] = {
            "type": self.stix_type,
            "spec_version": "2.1",
            "id": self.stix_id,
            "created": created,
            "modified": created,
            "name": self.name,
            "confidence": int(self.confidence),
            "object_marking_refs": [_marking_id(coerce_tlp(self.tlp))],
            "x_osint_entity_type": self.entity_type,
            "x_evidence_ids": list(self.evidence_ids),
        }
        if self.description:
            obj["description"] = self.description
        if self.aliases:
            obj["aliases"] = list(self.aliases)
        if self.valid_from:
            obj["x_valid_from"] = _stix_time(self.valid_from)
        if self.valid_until:
            obj["x_valid_until"] = _stix_time(self.valid_until)
        return obj


@dataclass(frozen=True)
class StixRelationship:
    relationship_id: str
    relationship_type: str
    source_ref: str
    target_ref: str
    tlp: TLP = TLP.AMBER
    confidence: int = 0
    valid_from: Optional[datetime] = None
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not (self.relationship_id or "").strip():
            raise StixError("relationship_id es obligatorio.")
        if not (self.relationship_type or "").strip():
            raise StixError("relationship_type es obligatorio.")
        if not self.source_ref.startswith(("identity--", "infrastructure--", "location--", "event--", "user-account--", "report--", "observed-data--", "indicator--", "malware--", "threat-actor--", "campaign--", "tool--")):
            raise StixError(f"source_ref no es un SDO/SCO STIX: {self.source_ref}")
        if not self.target_ref.startswith(("identity--", "infrastructure--", "location--", "event--", "user-account--", "report--", "observed-data--", "indicator--", "malware--", "threat-actor--", "campaign--", "tool--")):
            raise StixError(f"target_ref no es un SDO/SCO STIX: {self.target_ref}")
        if not 0 <= int(self.confidence) <= 100:
            raise StixError("confidence debe estar entre 0 y 100.")
        coerce_tlp(self.tlp)

    @property
    def stix_id(self) -> str:
        return _stix_id("relationship", self.relationship_id)

    def to_stix(self) -> dict[str, Any]:
        created = _stix_time(self.valid_from)
        return {
            "type": "relationship",
            "spec_version": "2.1",
            "id": self.stix_id,
            "created": created,
            "modified": created,
            "relationship_type": self.relationship_type,
            "source_ref": self.source_ref,
            "target_ref": self.target_ref,
            "confidence": int(self.confidence),
            "object_marking_refs": [_marking_id(coerce_tlp(self.tlp))],
            "x_evidence_ids": list(self.evidence_ids),
        }


def _marking_definition(tlp: TLP) -> dict[str, Any]:
    return {
        "type": "marking-definition",
        "spec_version": "2.1",
        "id": _marking_id(tlp),
        "created": _stix_time(_EPOCH),
        "definition_type": "tlp",
        "definition": {"tlp": tlp.value.split(":", 1)[-1].lower()},
    }


def export_stix_bundle(
    entities: Iterable[StixEntity],
    relationships: Iterable[StixRelationship] = (),
    *,
    bundle_id: Optional[str] = None,
) -> dict[str, Any]:
    """Construye un bundle STIX 2.1 determinista y validable."""
    entity_list = list(entities)
    if not entity_list:
        raise StixError("Un bundle STIX no puede estar vacío.")
    objects: list[dict[str, Any]] = []
    tlps: set[TLP] = set()
    known_ids: set[str] = set()
    for entity in entity_list:
        objects.append(entity.to_stix())
        tlps.add(coerce_tlp(entity.tlp))
        known_ids.add(entity.stix_id)
    for relationship in relationships:
        if relationship.source_ref not in known_ids or relationship.target_ref not in known_ids:
            raise StixError(
                "La relación referencia una entidad ausente del bundle: "
                f"{relationship.source_ref} -> {relationship.target_ref}"
            )
        objects.append(relationship.to_stix())
        tlps.add(coerce_tlp(relationship.tlp))
    for tlp in sorted(tlps, key=lambda item: item.value):
        objects.append(_marking_definition(tlp))
    objects.sort(key=lambda item: (item["type"], item["id"]))
    digest = hashlib.sha256(
        json.dumps(objects, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    identifier = bundle_id or _stix_id("bundle", digest)
    return {
        "type": "bundle",
        "id": identifier,
        "spec_version": "2.1",
        "objects": objects,
    }


def bundle_to_json(bundle: Mapping[str, Any]) -> str:
    return json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


__all__ = [
    "STIX_TYPE_MAP",
    "StixEntity",
    "StixError",
    "StixRelationship",
    "bundle_to_json",
    "export_stix_bundle",
]
