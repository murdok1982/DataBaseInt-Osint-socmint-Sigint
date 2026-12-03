"""Modelos del Evidence Vault."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Mapping

from app.services.governance.tlp import TLP, coerce_tlp

#: Hash previo del primer eslabón (64 ceros).
GENESIS_HASH = "0" * 64


class EvidenceVaultError(ValueError):
    """Error de dominio del vault (registro inválido o duplicado)."""


class EvidenceKind(str, Enum):
    """Capas separadas de evidencia."""

    ORIGINAL = "ORIGINAL"
    ACQUISITION_METADATA = "ACQUISITION_METADATA"
    EXTRACTION = "EXTRACTION"
    ANNOTATION = "ANNOTATION"
    PROPOSAL = "PROPOSAL"


def utc_now() -> datetime:
    """Instante UTC con microsegundos (serializable de forma estable)."""
    return datetime.now(tz=timezone.utc)


def canonical_json(payload: Mapping[str, Any]) -> str:
    """JSON canónico (RFC 8785 simplificado) para hashing reproducible."""
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


@dataclass(frozen=True)
class EvidenceRecord:
    """Eslabón inmutable del ledger de evidencia."""

    evidence_id: str
    kind: EvidenceKind
    content_sha256: str
    prev_hash: str
    chain_hash: str
    mission_id: str
    source_id: str
    tlp: TLP
    captured_at: datetime
    size_bytes: int
    mime_type: str = "application/octet-stream"
    metadata: dict[str, Any] = field(default_factory=dict)
    supporting_evidence_ids: tuple[str, ...] = ()
    canonicalization: str = "json-sorted-key-v1"

    def __post_init__(self) -> None:
        if len(self.content_sha256) != 64 or len(self.prev_hash) != 64:
            raise EvidenceVaultError("Los hashes deben ser SHA-256 hex de 64 chars.")
        if len(self.chain_hash) != 64:
            raise EvidenceVaultError("chain_hash inválido.")
        if self.size_bytes < 0:
            raise EvidenceVaultError("size_bytes no puede ser negativo.")
        if not self.evidence_id.strip():
            raise EvidenceVaultError("evidence_id es obligatorio.")
        if not self.mission_id.strip():
            raise EvidenceVaultError("mission_id es obligatorio.")
        coerce_tlp(self.tlp)

    def canonical_payload(self) -> dict[str, Any]:
        """Campos que participan en el hash del eslabón (excluye ``chain_hash``)."""
        return {
            "evidence_id": self.evidence_id,
            "kind": self.kind.value,
            "content_sha256": self.content_sha256,
            "prev_hash": self.prev_hash,
            "mission_id": self.mission_id,
            "source_id": self.source_id,
            "tlp": coerce_tlp(self.tlp).value,
            "captured_at": self.captured_at.astimezone(timezone.utc).isoformat(),
            "size_bytes": self.size_bytes,
            "mime_type": self.mime_type,
            "metadata": self.metadata,
            "supporting_evidence_ids": list(self.supporting_evidence_ids),
            "canonicalization": self.canonicalization,
        }

    def compute_chain_hash(self) -> str:
        """SHA-256 del eslabón: ``H(prev_hash ‖ payload_canónico)``."""
        material = f"{self.prev_hash}\x1f{canonical_json(self.canonical_payload())}"
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def with_chain_hash(self) -> "EvidenceRecord":
        """Copia con el ``chain_hash`` recalculado."""
        return EvidenceRecord(
            evidence_id=self.evidence_id,
            kind=self.kind,
            content_sha256=self.content_sha256,
            prev_hash=self.prev_hash,
            chain_hash=self.compute_chain_hash(),
            mission_id=self.mission_id,
            source_id=self.source_id,
            tlp=self.tlp,
            captured_at=self.captured_at,
            size_bytes=self.size_bytes,
            mime_type=self.mime_type,
            metadata=dict(self.metadata),
            supporting_evidence_ids=tuple(self.supporting_evidence_ids),
            canonicalization=self.canonicalization,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialización completa para el ledger."""
        payload = self.canonical_payload()
        payload["chain_hash"] = self.chain_hash
        return payload

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EvidenceRecord":
        """Reconstruye un registro desde JSONL."""
        captured = data.get("captured_at")
        if isinstance(captured, str):
            captured = datetime.fromisoformat(captured)
        if captured is None:
            raise EvidenceVaultError("captured_at es obligatorio.")
        if captured.tzinfo is None:
            captured = captured.replace(tzinfo=timezone.utc)
        metadata = data.get("metadata") or {}
        if not isinstance(metadata, dict):
            raise EvidenceVaultError("metadata debe ser un objeto JSON.")
        return cls(
            evidence_id=str(data["evidence_id"]),
            kind=EvidenceKind(str(data["kind"])),
            content_sha256=str(data["content_sha256"]),
            prev_hash=str(data["prev_hash"]),
            chain_hash=str(data["chain_hash"]),
            mission_id=str(data["mission_id"]),
            source_id=str(data.get("source_id") or ""),
            tlp=TLP(str(data["tlp"])),
            captured_at=captured,
            size_bytes=int(data["size_bytes"]),
            mime_type=str(data.get("mime_type") or "application/octet-stream"),
            metadata=metadata,
            supporting_evidence_ids=tuple(
                str(item) for item in data.get("supporting_evidence_ids") or ()
            ),
            canonicalization=str(data.get("canonicalization") or "json-sorted-key-v1"),
        )


def new_evidence_id() -> str:
    """UUIDv4 para evidencia (el contrato usa UUIDv7 cuando la DB lo crea)."""
    return str(uuid.uuid4())


__all__ = [
    "GENESIS_HASH",
    "EvidenceKind",
    "EvidenceRecord",
    "EvidenceVaultError",
    "canonical_json",
    "new_evidence_id",
    "utc_now",
]
