"""Almacenes del Evidence Vault.

``MemoryVaultStore`` se usa en tests y en despliegues efímeros.
``JsonlVaultStore`` es un almacén local append-only: un blob por evidencia y un
``ledger.jsonl`` con un eslabón por línea. Escribe con ``O_APPEND`` y ``fsync``;
nunca reescribe líneas existentes. En producción se sustituye por almacenamiento
WORM/objeto inmutable con la misma interfaz.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Iterator, Protocol, runtime_checkable

from app.services.evidence_vault.models import (
    GENESIS_HASH,
    EvidenceRecord,
    EvidenceVaultError,
)


@runtime_checkable
class VaultStore(Protocol):
    """Contrato mínimo de persistencia del vault."""

    def append_record(self, record: EvidenceRecord) -> None: ...

    def records(self) -> list[EvidenceRecord]: ...

    def get_record(self, evidence_id: str) -> EvidenceRecord | None: ...

    def put_blob(self, evidence_id: str, content: bytes) -> None: ...

    def get_blob(self, evidence_id: str) -> bytes | None: ...

    def last_chain_hash(self) -> str: ...


class MemoryVaultStore:
    """Almacén en memoria con orden de inserción (tests y modo efímero)."""

    def __init__(self) -> None:
        self._records: list[EvidenceRecord] = []
        self._by_id: dict[str, EvidenceRecord] = {}
        self._blobs: dict[str, bytes] = {}
        self._lock = threading.RLock()

    def append_record(self, record: EvidenceRecord) -> None:
        with self._lock:
            if record.evidence_id in self._by_id:
                raise EvidenceVaultError(
                    f"evidence_id duplicado: {record.evidence_id}"
                )
            self._records.append(record)
            self._by_id[record.evidence_id] = record

    def records(self) -> list[EvidenceRecord]:
        with self._lock:
            return list(self._records)

    def get_record(self, evidence_id: str) -> EvidenceRecord | None:
        with self._lock:
            return self._by_id.get(evidence_id)

    def put_blob(self, evidence_id: str, content: bytes) -> None:
        with self._lock:
            if evidence_id in self._blobs:
                raise EvidenceVaultError(f"blob duplicado: {evidence_id}")
            self._blobs[evidence_id] = bytes(content)

    def get_blob(self, evidence_id: str) -> bytes | None:
        with self._lock:
            return self._blobs.get(evidence_id)

    def last_chain_hash(self) -> str:
        with self._lock:
            return self._records[-1].chain_hash if self._records else GENESIS_HASH


class JsonlVaultStore:
    """Ledger append-only en disco con blobs separados."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self.root = Path(root)
        self.blobs_dir = self.root / "blobs"
        self.ledger_path = self.root / "ledger.jsonl"
        self.blobs_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._records: list[EvidenceRecord] = []
        self._by_id: dict[str, EvidenceRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self.ledger_path.exists():
            return
        with self.ledger_path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                text = line.strip()
                if not text:
                    continue
                try:
                    record = EvidenceRecord.from_dict(json.loads(text))
                except Exception as exc:  # pragma: no cover - corrupción externa
                    raise EvidenceVaultError(
                        f"ledger corrupto en la línea {line_number}: {exc}"
                    ) from exc
                if record.evidence_id in self._by_id:
                    raise EvidenceVaultError(
                        f"evidence_id duplicado en ledger: {record.evidence_id}"
                    )
                self._records.append(record)
                self._by_id[record.evidence_id] = record

    def append_record(self, record: EvidenceRecord) -> None:
        with self._lock:
            if record.evidence_id in self._by_id:
                raise EvidenceVaultError(
                    f"evidence_id duplicado: {record.evidence_id}"
                )
            payload = json.dumps(
                record.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            fd = os.open(
                self.ledger_path,
                os.O_APPEND | os.O_CREAT | os.O_WRONLY,
                0o600,
            )
            try:
                os.write(fd, payload + b"\n")
                os.fsync(fd)
            finally:
                os.close(fd)
            self._records.append(record)
            self._by_id[record.evidence_id] = record

    def records(self) -> list[EvidenceRecord]:
        with self._lock:
            return list(self._records)

    def get_record(self, evidence_id: str) -> EvidenceRecord | None:
        with self._lock:
            return self._by_id.get(evidence_id)

    def _blob_path(self, evidence_id: str) -> Path:
        safe = "".join(ch for ch in evidence_id if ch.isalnum() or ch in "-_")
        if not safe or safe != evidence_id:
            raise EvidenceVaultError("evidence_id contiene caracteres no permitidos.")
        return self.blobs_dir / f"{safe}.bin"

    def put_blob(self, evidence_id: str, content: bytes) -> None:
        path = self._blob_path(evidence_id)
        with self._lock:
            if path.exists():
                raise EvidenceVaultError(f"blob duplicado: {evidence_id}")
            with path.open("xb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())

    def get_blob(self, evidence_id: str) -> bytes | None:
        path = self._blob_path(evidence_id)
        if not path.exists():
            return None
        return path.read_bytes()

    def last_chain_hash(self) -> str:
        with self._lock:
            return self._records[-1].chain_hash if self._records else GENESIS_HASH

    def iter_ledger_lines(self) -> Iterator[str]:  # pragma: no cover - diagnóstico
        """Itera las líneas físicas del ledger (para inspección manual)."""
        with self.ledger_path.open("r", encoding="utf-8") as handle:
            yield from handle


__all__ = ["JsonlVaultStore", "MemoryVaultStore", "VaultStore"]
