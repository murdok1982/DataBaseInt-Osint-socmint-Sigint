"""Tests del motor de informes (REQ-12, AC-21)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.governance.tlp import TLP
from app.services.reporting.builder import (
    AssertionType,
    EvidenceManifestEntry,
    KeyJudgment,
    MANDATORY_SECTIONS,
    ReportBuilder,
    ReportInput,
    ReportValidationError,
    SourceManifestEntry,
)

GENERATED = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
SHA = "a" * 64


def _input(**kwargs: object) -> ReportInput:
    base = dict(
        title="Informe de prueba",
        mission_id="m-1",
        created_by="analyst-1",
        executive_summary="Resumen ejecutivo con evidencia.",
        scope="Alcance autorizado de la misión.",
        methodology="Metodología OSINT documentada.",
        key_judgments=(
            KeyJudgment(
                text="ACME operó una infraestructura",
                assertion_type=AssertionType.FACT,
                evidence_ids=("ev-1",),
            ),
            KeyJudgment(
                text="Se recomienda ampliar la verificación",
                assertion_type=AssertionType.RECOMMENDATION,
            ),
        ),
        findings=("Hallazgo uno",),
        relationships=("ACME —USES— dominio",),
        contradictions=("La fecha difiere entre fuentes",),
        alternative_hypotheses=("La infraestructura podría ser compartida",),
        limitations=("Cobertura temporal limitada",),
        intelligence_gaps=("Falta confirmación independiente",),
        recommendations=("Verificar el certificado",),
        evidence=(
            EvidenceManifestEntry(evidence_id="ev-1", sha256=SHA, tlp=TLP.GREEN),
        ),
        sources=(
            SourceManifestEntry(source_id="src-1", name="Registro público", reliability="B"),
        ),
        model_versions={"extractor": "v1"},
        tlp=TLP.GREEN,
        generated_at=GENERATED,
    )
    base.update(kwargs)
    return ReportInput(**base)  # type: ignore[arg-type]


def test_report_contains_all_mandatory_sections() -> None:
    report = ReportBuilder().build(_input())
    sections = report.to_dict()["sections"]
    for section in MANDATORY_SECTIONS:
        assert section in sections
    markdown = report.markdown()
    for section in MANDATORY_SECTIONS:
        assert f"## {section}" in markdown


def test_report_is_reproducible() -> None:
    first = ReportBuilder().build(_input())
    second = ReportBuilder().build(_input())
    assert first.report_sha256 == second.report_sha256
    assert first.to_dict()["manifest"]["evidence_sha256"] == second.to_dict()["manifest"]["evidence_sha256"]
    assert first.markdown() == second.markdown()


def test_factual_judgment_without_evidence_is_rejected() -> None:
    with pytest.raises(ReportValidationError):
        KeyJudgment(
            text="Hecho sin evidencia",
            assertion_type=AssertionType.FACT,
        )


def test_hypothesis_without_evidence_is_allowed_but_labeled() -> None:
    hypothesis = KeyJudgment(
        text="Podría existir una relación no confirmada",
        assertion_type=AssertionType.HYPOTHESIS,
    )
    report = ReportBuilder().build(_input(key_judgments=(hypothesis,)))
    rendered = report.markdown()
    assert "[HYPOTHESIS]" in rendered
    assert "no son hechos" in rendered


def test_evidence_tlp_cannot_be_downgraded() -> None:
    with pytest.raises(ValueError):
        _input(
            tlp=TLP.GREEN,
            evidence=(
                EvidenceManifestEntry(evidence_id="ev-red", sha256=SHA, tlp=TLP.RED),
            ),
        )


def test_manifest_hashes_are_present() -> None:
    report = ReportBuilder().build(_input()).to_dict()
    manifest = report["manifest"]
    assert len(manifest["evidence_sha256"]) == 64
    assert len(manifest["sources_sha256"]) == 64
    assert manifest["evidence_count"] == 1
    assert manifest["model_versions"] == {"extractor": "v1"}


def test_empty_sections_are_explicit() -> None:
    report = ReportBuilder().build(
        _input(
            findings=(),
            relationships=(),
            contradictions=(),
            intelligence_gaps=(),
            recommendations=(),
        )
    )
    markdown = report.markdown()
    assert "No se identificaron elementos." in markdown
    assert "No se detectaron contradicciones." in markdown
