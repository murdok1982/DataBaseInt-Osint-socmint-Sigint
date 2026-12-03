"""Tests del Evidence Vault (REQ-03, AC-05, AC-06)."""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.services.evidence_vault.chain import EvidenceVault
from app.services.evidence_vault.manifest import (
    CheckpointRegistry,
    build_manifest,
    sign_manifest,
    verify_manifest,
)
from app.services.evidence_vault.models import EvidenceKind, EvidenceVaultError
from app.services.evidence_vault.store import JsonlVaultStore, MemoryVaultStore

KEY = "clave-de-firma-del-vault-32-bytes-0123456789"


def _vault() -> EvidenceVault:
    return EvidenceVault(MemoryVaultStore())


def test_append_and_verify_chain() -> None:
    vault = _vault()
    first = vault.append(
        b"informe original",
        kind=EvidenceKind.ORIGINAL,
        mission_id="m-1",
        source_id="src-1",
        metadata={"filename": "informe.pdf"},
    )
    second = vault.append(
        b'{"entity": "ACME"}',
        kind=EvidenceKind.EXTRACTION,
        mission_id="m-1",
        source_id="nlp",
        supporting_evidence_ids=[first.evidence_id],
    )
    result = vault.verify()
    assert result.valid is True
    assert result.records_checked == 2
    assert first.prev_hash == "0" * 64
    assert second.prev_hash == first.chain_hash
    assert vault.content(first.evidence_id) == b"informe original"


def test_blob_tampering_is_detected() -> None:
    store = MemoryVaultStore()
    vault = EvidenceVault(store)
    record = vault.append(b"contenido original", kind="ORIGINAL", mission_id="m-1")
    store._blobs[record.evidence_id] = b"contenido alterado"  # noqa: SLF001
    result = vault.verify()
    assert result.valid is False
    assert result.first_invalid_index == 0
    assert result.first_invalid_evidence_id == record.evidence_id
    assert "manipulación" in result.reason.lower()


def test_metadata_tampering_breaks_chain_hash() -> None:
    store = MemoryVaultStore()
    vault = EvidenceVault(store)
    record = vault.append(b"contenido", kind="ORIGINAL", mission_id="m-1")
    tampered = dataclasses.replace(record, metadata={"injected": True})
    store._records[0] = tampered  # noqa: SLF001
    result = vault.verify(check_blobs=False)
    assert result.valid is False
    assert "metadatos" in result.reason.lower()


def test_duplicate_and_empty_are_rejected() -> None:
    vault = _vault()
    with pytest.raises(EvidenceVaultError):
        vault.append(b"", kind="ORIGINAL", mission_id="m-1")
    vault.append(b"x", kind="ORIGINAL", mission_id="m-1", evidence_id="ev-1")
    with pytest.raises(EvidenceVaultError):
        vault.append(b"y", kind="ORIGINAL", mission_id="m-1", evidence_id="ev-1")


def test_jsonl_store_persists_and_verifies(tmp_path: Path) -> None:
    store = JsonlVaultStore(tmp_path / "vault")
    vault = EvidenceVault(store)
    record = vault.append(
        b"evidencia persistente",
        kind="ORIGINAL",
        mission_id="m-2",
        source_id="sensor-sintetico",
        metadata={"sensor": "S-1"},
    )
    reopened = EvidenceVault(JsonlVaultStore(tmp_path / "vault"))
    assert reopened.get(record.evidence_id) is not None
    assert reopened.verify().valid is True
    blob = tmp_path / "vault" / "blobs" / f"{record.evidence_id}.bin"
    blob.write_bytes(b"manipulado")
    result = reopened.verify()
    assert result.valid is False
    assert result.first_invalid_evidence_id == record.evidence_id


def test_manifest_signs_and_detects_tampering() -> None:
    vault = _vault()
    vault.append(b"a", kind="ORIGINAL", mission_id="m-3")
    vault.append(b"b", kind="EXTRACTION", mission_id="m-3")
    manifest = build_manifest(
        vault.records(),
        mission_id="m-3",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        model_versions={"extractor": "v1"},
    )
    signed = sign_manifest(manifest, KEY, signer="analyst-1")
    assert verify_manifest(signed, KEY) is True
    assert verify_manifest(signed, "otra-clave-de-32-bytes-000000000000") is False

    tampered_manifest = dataclasses.replace(
        manifest,
        entries=(dataclasses.replace(manifest.entries[0], tlp="TLP:RED"),)
        + tuple(manifest.entries[1:]),
    )
    tampered = dataclasses.replace(signed, manifest=tampered_manifest)
    assert verify_manifest(tampered, KEY) is False


def test_manifest_is_reproducible() -> None:
    vault = _vault()
    vault.append(b"a", kind="ORIGINAL", mission_id="m-4")
    created = datetime(2026, 2, 1, tzinfo=timezone.utc)
    first = build_manifest(vault.records(), created_at=created)
    second = build_manifest(vault.records(), created_at=created)
    assert first.compute_sha256() == second.compute_sha256()


def test_checkpoint_detects_truncation(tmp_path: Path) -> None:
    root = tmp_path / "vault"
    vault = EvidenceVault(JsonlVaultStore(root))
    vault.append(b"a", kind="ORIGINAL", mission_id="m-5")
    vault.append(b"b", kind="ORIGINAL", mission_id="m-5")
    registry = CheckpointRegistry()
    checkpoint = registry.register(vault, signer="auditor", key=KEY)
    ok, reason = registry.verify(vault, checkpoint, KEY)
    assert ok is True, reason

    ledger = root / "ledger.jsonl"
    lines = ledger.read_text(encoding="utf-8").splitlines()
    ledger.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    reopened = EvidenceVault(JsonlVaultStore(root))
    ok, reason = registry.verify(reopened, checkpoint, KEY)
    assert ok is False
    assert "trunc" in reason.lower()

    ok, _ = registry.verify(reopened, dataclasses.replace(checkpoint, sequence=999), KEY)
    assert ok is False
