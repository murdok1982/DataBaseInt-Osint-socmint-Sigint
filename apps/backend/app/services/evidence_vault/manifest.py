"""Manifiestos firmados y checkpoints externos.

Un manifiesto es una fotografía reproducible de un conjunto de evidencia. La
firma HMAC-SHA256 se calcula con una clave que **no** se guarda junto a los
datos firmados. Los checkpoints permiten detectar truncamientos del ledger
(borrar los últimos eslabones) comparando el último hash con un valor externo.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Iterable, Mapping, Optional

from app.services.evidence_vault.models import (
    EvidenceRecord,
    EvidenceVaultError,
    canonical_json,
    utc_now,
)
from app.services.governance.pseudonymization import require_key

if TYPE_CHECKING:  # pragma: no cover - solo tipado
    from app.services.evidence_vault.chain import EvidenceVault


MANIFEST_VERSION = "vault-manifest-v1"


@dataclass(frozen=True)
class ManifestEntry:
    """Entrada de una evidencia dentro del manifiesto."""

    evidence_id: str
    content_sha256: str
    chain_hash: str
    kind: str
    tlp: str
    captured_at: str

    def to_dict(self) -> dict[str, str]:
        return {
            "evidence_id": self.evidence_id,
            "content_sha256": self.content_sha256,
            "chain_hash": self.chain_hash,
            "kind": self.kind,
            "tlp": self.tlp,
            "captured_at": self.captured_at,
        }

    @classmethod
    def from_record(cls, record: EvidenceRecord) -> "ManifestEntry":
        return cls(
            evidence_id=record.evidence_id,
            content_sha256=record.content_sha256,
            chain_hash=record.chain_hash,
            kind=record.kind.value,
            tlp=record.tlp.value,
            captured_at=record.captured_at.astimezone(timezone.utc).isoformat(),
        )


@dataclass(frozen=True)
class Manifest:
    """Manifiesto canónico de un lote de evidencia."""

    mission_id: str
    created_at: datetime
    entries: tuple[ManifestEntry, ...]
    model_versions: dict[str, str] = field(default_factory=dict)
    version: str = MANIFEST_VERSION

    def __post_init__(self) -> None:
        if not self.entries:
            raise EvidenceVaultError("Un manifiesto no puede estar vacío.")
        if not self.mission_id.strip():
            raise EvidenceVaultError("mission_id es obligatorio.")

    def canonical_payload(self) -> dict[str, object]:
        return {
            "version": self.version,
            "mission_id": self.mission_id,
            "created_at": self.created_at.astimezone(timezone.utc).isoformat(),
            "model_versions": dict(sorted(self.model_versions.items())),
            "entries": [entry.to_dict() for entry in self.entries],
        }

    def compute_sha256(self) -> str:
        """SHA-256 del manifiesto canónico (sin firma)."""
        return hashlib.sha256(canonical_json(self.canonical_payload()).encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, object]:
        payload = self.canonical_payload()
        payload["manifest_sha256"] = self.compute_sha256()
        return payload


@dataclass(frozen=True)
class SignedManifest:
    """Manifiesto + firma HMAC-SHA256 del firmante."""

    manifest: Manifest
    signature: str
    signer: str
    algorithm: str = "HMAC-SHA256"

    def to_dict(self) -> dict[str, object]:
        payload = self.manifest.to_dict()
        payload.update(
            {
                "signature": self.signature,
                "signer": self.signer,
                "algorithm": self.algorithm,
            }
        )
        return payload


def _signature_material(manifest: Manifest, signer: str) -> bytes:
    return canonical_json(
        {
            "manifest_sha256": manifest.compute_sha256(),
            "signer": signer,
            "algorithm": "HMAC-SHA256",
        }
    ).encode("utf-8")


def sign_manifest(
    manifest: Manifest, key: str | bytes, *, signer: str
) -> SignedManifest:
    """Firma un manifiesto con HMAC-SHA256.

    :raises ValueError: si la clave es demasiado corta o falta el firmante.
    """
    secret = require_key(key)
    if not (signer or "").strip():
        raise ValueError("El firmante es obligatorio.")
    signature = hmac.new(
        secret, _signature_material(manifest, signer), hashlib.sha256
    ).hexdigest()
    return SignedManifest(manifest=manifest, signature=signature, signer=signer.strip())


def verify_manifest(signed: SignedManifest, key: str | bytes) -> bool:
    """Verifica firma y hash interno del manifiesto."""
    try:
        secret = require_key(key)
    except ValueError:
        return False
    material = _signature_material(signed.manifest, signed.signer)
    expected = hmac.new(secret, material, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signed.signature):
        return False
    # La firma cubre ``manifest_sha256``; si el manifiesto cambió, el HMAC
    # recalculado ya no coincide. No se acepta una firma sin manifiesto.
    return True


def signer_material(signed: SignedManifest) -> bytes:
    """Material firmado (expuesto para auditoría reproducible)."""
    return _signature_material(signed.manifest, signed.signer)


def build_manifest(
    records: Iterable[EvidenceRecord],
    *,
    mission_id: Optional[str] = None,
    created_at: Optional[datetime] = None,
    model_versions: Optional[Mapping[str, str]] = None,
) -> Manifest:
    """Construye un manifiesto determinista a partir de los registros."""
    items = sorted(records, key=lambda record: (record.captured_at, record.evidence_id))
    if not items:
        raise EvidenceVaultError("No hay registros para el manifiesto.")
    missions = {record.mission_id for record in items}
    resolved_mission = mission_id or (missions.pop() if len(missions) == 1 else "MULTI")
    entries = tuple(ManifestEntry.from_record(record) for record in items)
    return Manifest(
        mission_id=resolved_mission,
        created_at=created_at or utc_now(),
        entries=entries,
        model_versions=dict(model_versions or {}),
    )


@dataclass(frozen=True)
class Checkpoint:
    """Punto de control externo de la cadena."""

    sequence: int
    chain_hash: str
    created_at: datetime
    signer: str
    signature: str = ""

    def __post_init__(self) -> None:
        if self.sequence < 0:
            raise ValueError("sequence no puede ser negativa.")
        if len(self.chain_hash) != 64:
            raise ValueError("chain_hash inválido.")
        if not self.signer.strip():
            raise ValueError("El checkpoint necesita firmante.")

    def to_dict(self) -> dict[str, object]:
        return {
            "sequence": self.sequence,
            "chain_hash": self.chain_hash,
            "created_at": self.created_at.astimezone(timezone.utc).isoformat(),
            "signer": self.signer,
            "signature": self.signature,
        }


class CheckpointRegistry:
    """Registro en memoria de checkpoints; en producción, almacenamiento externo."""

    def __init__(self) -> None:
        self._checkpoints: list[Checkpoint] = []

    def register(
        self, vault: "EvidenceVault", *, signer: str, key: str | bytes
    ) -> Checkpoint:
        """Crea y firma un checkpoint del estado actual del vault."""
        secret = require_key(key)
        records = vault.records()
        created = utc_now()
        material = canonical_json(
            {
                "sequence": len(records),
                "chain_hash": vault.last_hash(),
                "created_at": created.astimezone(timezone.utc).isoformat(),
                "signer": signer,
            }
        ).encode("utf-8")
        checkpoint = Checkpoint(
            sequence=len(records),
            chain_hash=vault.last_hash(),
            created_at=created,
            signer=signer.strip(),
            signature=hmac.new(secret, material, hashlib.sha256).hexdigest(),
        )
        self._checkpoints.append(checkpoint)
        return checkpoint

    def verify(
        self, vault: "EvidenceVault", checkpoint: Checkpoint, key: str | bytes
    ) -> tuple[bool, str]:
        """Comprueba firma y que el ledger no se haya truncado/alterado."""
        secret = require_key(key)
        material = canonical_json(
            {
                "sequence": checkpoint.sequence,
                "chain_hash": checkpoint.chain_hash,
                "created_at": checkpoint.created_at.astimezone(timezone.utc).isoformat(),
                "signer": checkpoint.signer,
            }
        ).encode("utf-8")
        expected = hmac.new(secret, material, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, checkpoint.signature):
            return False, "Firma del checkpoint inválida."
        records = vault.records()
        if len(records) < checkpoint.sequence:
            return False, "El ledger fue truncado por debajo del checkpoint."
        if checkpoint.sequence and records[checkpoint.sequence - 1].chain_hash != checkpoint.chain_hash:
            return False, "El hash del checkpoint no coincide con el ledger."
        return True, "Checkpoint verificado."

    def checkpoints(self) -> tuple[Checkpoint, ...]:
        return tuple(self._checkpoints)


__all__ = [
    "MANIFEST_VERSION",
    "Checkpoint",
    "CheckpointRegistry",
    "Manifest",
    "ManifestEntry",
    "SignedManifest",
    "build_manifest",
    "sign_manifest",
    "signer_material",
    "verify_manifest",
]
