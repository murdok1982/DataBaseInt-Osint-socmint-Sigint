"""Cadena de custodia verificable del Evidence Vault."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable, Optional

from app.services.evidence_vault.models import (
    GENESIS_HASH,
    EvidenceKind,
    EvidenceRecord,
    EvidenceVaultError,
    new_evidence_id,
    utc_now,
)
from app.services.evidence_vault.store import MemoryVaultStore, VaultStore
from app.services.governance.tlp import TLP, coerce_tlp


@dataclass(frozen=True)
class VerificationResult:
    """Resultado de verificar la cadena completa."""

    valid: bool
    records_checked: int
    first_invalid_index: Optional[int] = None
    first_invalid_evidence_id: Optional[str] = None
    reason: str = ""
    blob_mismatches: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        return {
            "valid": self.valid,
            "records_checked": self.records_checked,
            "first_invalid_index": self.first_invalid_index,
            "first_invalid_evidence_id": self.first_invalid_evidence_id,
            "reason": self.reason,
            "blob_mismatches": list(self.blob_mismatches),
        }


class EvidenceVault:
    """Ledger append-only de evidencia con hash chain.

    El vault **no** decide si una evidencia es admisible: solo garantiza que los
    bytes y los metadatos no han cambiado desde su captura. La validación
    analítica pertenece a ATENEA y al revisor humano.
    """

    def __init__(self, store: VaultStore | None = None) -> None:
        self.store: VaultStore = store or MemoryVaultStore()

    # --- escritura ---------------------------------------------------
    def append(
        self,
        content: bytes,
        *,
        kind: EvidenceKind | str,
        mission_id: str,
        source_id: str = "",
        tlp: TLP | str = TLP.AMBER,
        mime_type: str = "application/octet-stream",
        metadata: Optional[dict[str, object]] = None,
        supporting_evidence_ids: Iterable[str] = (),
        captured_at: Optional[datetime] = None,
        evidence_id: Optional[str] = None,
    ) -> EvidenceRecord:
        """Añade un eslabón y devuelve el registro sellado.

        :raises EvidenceVaultError: si el contenido está vacío o el id existe.
        """
        if not isinstance(content, (bytes, bytearray)):
            raise EvidenceVaultError("El contenido debe ser bytes.")
        payload = bytes(content)
        if not payload:
            raise EvidenceVaultError("No se almacena evidencia vacía.")
        evidence_kind = EvidenceKind(
            kind.value if isinstance(kind, EvidenceKind) else str(kind)
        )
        identifier = (evidence_id or new_evidence_id()).strip()
        if self.store.get_record(identifier) is not None:
            raise EvidenceVaultError(f"evidence_id duplicado: {identifier}")
        if self.store.get_blob(identifier) is not None:
            raise EvidenceVaultError(f"blob duplicado: {identifier}")

        content_sha = hashlib.sha256(payload).hexdigest()
        prev_hash = self.store.last_chain_hash()
        record = EvidenceRecord(
            evidence_id=identifier,
            kind=evidence_kind,
            content_sha256=content_sha,
            prev_hash=prev_hash,
            chain_hash="0" * 64,
            mission_id=mission_id,
            source_id=source_id,
            tlp=coerce_tlp(tlp),
            captured_at=captured_at or utc_now(),
            size_bytes=len(payload),
            mime_type=mime_type,
            metadata=dict(metadata or {}),
            supporting_evidence_ids=tuple(str(item) for item in supporting_evidence_ids),
        ).with_chain_hash()

        self.store.put_blob(identifier, payload)
        self.store.append_record(record)
        return record

    # --- lectura -----------------------------------------------------
    def get(self, evidence_id: str) -> EvidenceRecord | None:
        return self.store.get_record(evidence_id)

    def content(self, evidence_id: str) -> bytes | None:
        return self.store.get_blob(evidence_id)

    def records(self) -> list[EvidenceRecord]:
        return self.store.records()

    def last_hash(self) -> str:
        return self.store.last_chain_hash()

    # --- verificación ------------------------------------------------
    def verify(
        self,
        *,
        check_blobs: bool = True,
        expected_last_hash: Optional[str] = None,
    ) -> VerificationResult:
        """Verifica prev_hash, chain_hash y (opcionalmente) los bytes.

        Devuelve el **primer** eslabón roto; no lanza por corrupción para que el
        endpoint pueda informar del estado sin filtrar detalles internos.
        """
        expected_prev = GENESIS_HASH
        records = self.store.records()
        mismatches: list[str] = []
        for index, record in enumerate(records):
            if record.prev_hash != expected_prev:
                return VerificationResult(
                    valid=False,
                    records_checked=index,
                    first_invalid_index=index,
                    first_invalid_evidence_id=record.evidence_id,
                    reason="prev_hash no coincide con el eslabón anterior.",
                    blob_mismatches=tuple(mismatches),
                )
            if record.chain_hash != record.compute_chain_hash():
                return VerificationResult(
                    valid=False,
                    records_checked=index,
                    first_invalid_index=index,
                    first_invalid_evidence_id=record.evidence_id,
                    reason="chain_hash recalculado no coincide (metadatos alterados).",
                    blob_mismatches=tuple(mismatches),
                )
            if check_blobs:
                blob = self.store.get_blob(record.evidence_id)
                if blob is None:
                    mismatches.append(record.evidence_id)
                else:
                    digest = hashlib.sha256(blob).hexdigest()
                    if digest != record.content_sha256 or len(blob) != record.size_bytes:
                        mismatches.append(record.evidence_id)
            expected_prev = record.chain_hash

        if mismatches:
            first_id = mismatches[0]
            first_index = next(
                index
                for index, record in enumerate(records)
                if record.evidence_id == first_id
            )
            return VerificationResult(
                valid=False,
                records_checked=len(records),
                first_invalid_index=first_index,
                first_invalid_evidence_id=first_id,
                reason="Los bytes no coinciden con content_sha256 (manipulación).",
                blob_mismatches=tuple(mismatches),
            )

        if expected_last_hash is not None and expected_prev != expected_last_hash:
            return VerificationResult(
                valid=False,
                records_checked=len(records),
                first_invalid_index=len(records),
                reason="El último hash no coincide con el checkpoint externo.",
            )
        return VerificationResult(valid=True, records_checked=len(records))

    def verify_record(self, evidence_id: str) -> VerificationResult:
        """Verifica un único registro (sin recorrer la cadena completa)."""
        record = self.store.get_record(evidence_id)
        if record is None:
            return VerificationResult(
                valid=False,
                records_checked=0,
                reason="Evidencia no encontrada.",
            )
        if record.chain_hash != record.compute_chain_hash():
            return VerificationResult(
                valid=False,
                records_checked=0,
                first_invalid_evidence_id=evidence_id,
                reason="chain_hash inválido.",
            )
        blob = self.store.get_blob(evidence_id)
        if blob is None:
            return VerificationResult(
                valid=False,
                records_checked=0,
                first_invalid_evidence_id=evidence_id,
                reason="Blob ausente.",
            )
        if hashlib.sha256(blob).hexdigest() != record.content_sha256:
            return VerificationResult(
                valid=False,
                records_checked=0,
                first_invalid_evidence_id=evidence_id,
                reason="content_sha256 no coincide.",
            )
        return VerificationResult(valid=True, records_checked=1)


__all__ = ["EvidenceVault", "VerificationResult"]
