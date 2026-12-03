"""Constructor de informes de inteligencia reproducibles.

Un informe no convierte recomendaciones en hechos: cada juicio lleva su tipo de
aserción y, si es factual, evidencia verificable. El manifiesto incluye hashes de
fuentes/evidencia y versiones de modelo para poder reproducirlo.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Iterable, Mapping, Optional

from app.services.governance.tlp import TLP, coerce_tlp, enforce_result_tlp

MANDATORY_SECTIONS = (
    "Executive Summary",
    "Key Judgments",
    "Scope",
    "Methodology",
    "Sources",
    "Evidence",
    "Findings",
    "Relationships",
    "Contradictions",
    "Alternative Hypotheses",
    "Confidence",
    "Limitations",
    "Intelligence Gaps",
    "Recommendations",
    "Annexes",
)


class ReportValidationError(ValueError):
    """El informe no cumple las reglas de evidencia/aserción."""


class AssertionType(str, Enum):
    FACT = "FACT"
    INFERENCE = "INFERENCE"
    HYPOTHESIS = "HYPOTHESIS"
    ANALYST_VERIFIED = "ANALYST_VERIFIED"
    RECOMMENDATION = "RECOMMENDATION"
    GAP = "GAP"


@dataclass(frozen=True)
class KeyJudgment:
    """Juicio clave con tipo de aserción y evidencia."""

    text: str
    assertion_type: AssertionType
    evidence_ids: tuple[str, ...] = ()
    confidence_note: str = ""

    def __post_init__(self) -> None:
        if not (self.text or "").strip():
            raise ReportValidationError("El juicio no puede estar vacío.")
        if self.assertion_type in {
            AssertionType.FACT,
            AssertionType.INFERENCE,
            AssertionType.ANALYST_VERIFIED,
        } and not self.evidence_ids:
            raise ReportValidationError(
                f"Un juicio {self.assertion_type.value} exige evidencia."
            )
        if self.assertion_type is AssertionType.RECOMMENDATION and not self.text.lower().startswith(
            ("recomend", "se recomienda", "proponer", "considerar")
        ):
            # No se prohíbe la redacción, pero se recuerda que no es un hecho.
            pass

    def to_dict(self) -> dict[str, object]:
        return {
            "text": self.text,
            "assertion_type": self.assertion_type.value,
            "evidence_ids": list(self.evidence_ids),
            "confidence_note": self.confidence_note,
        }


@dataclass(frozen=True)
class EvidenceManifestEntry:
    evidence_id: str
    sha256: str
    tlp: TLP
    kind: str = "ORIGINAL"

    def __post_init__(self) -> None:
        if len(self.sha256) != 64:
            raise ReportValidationError("El manifiesto exige SHA-256 de 64 hex.")
        coerce_tlp(self.tlp)

    def to_dict(self) -> dict[str, str]:
        return {
            "evidence_id": self.evidence_id,
            "sha256": self.sha256,
            "tlp": self.tlp.value,
            "kind": self.kind,
        }


@dataclass(frozen=True)
class SourceManifestEntry:
    source_id: str
    name: str
    reliability: str = "C"
    independence_key: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "source_id": self.source_id,
            "name": self.name,
            "reliability": self.reliability,
            "independence_key": self.independence_key,
        }


@dataclass(frozen=True)
class ReportInput:
    title: str
    mission_id: str
    created_by: str
    executive_summary: str
    scope: str
    methodology: str
    key_judgments: tuple[KeyJudgment, ...] = ()
    findings: tuple[str, ...] = ()
    relationships: tuple[str, ...] = ()
    contradictions: tuple[str, ...] = ()
    alternative_hypotheses: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    intelligence_gaps: tuple[str, ...] = ()
    recommendations: tuple[str, ...] = ()
    evidence: tuple[EvidenceManifestEntry, ...] = ()
    sources: tuple[SourceManifestEntry, ...] = ()
    model_versions: Mapping[str, str] = field(default_factory=dict)
    tlp: TLP = TLP.AMBER
    generated_at: Optional[datetime] = None

    def __post_init__(self) -> None:
        for name in ("title", "mission_id", "created_by", "executive_summary", "scope", "methodology"):
            if not str(getattr(self, name) or "").strip():
                raise ReportValidationError(f"{name} es obligatorio.")
        coerce_tlp(self.tlp)
        if self.evidence:
            enforce_result_tlp([entry.tlp for entry in self.evidence], self.tlp)


@dataclass(frozen=True)
class IntelligenceReport:
    payload: Mapping[str, Any]
    rendered: str
    report_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return dict(self.payload)

    def markdown(self) -> str:
        return self.rendered


def _canonical(payload: Mapping[str, Any]) -> str:
    import json

    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _bullet(items: Iterable[str], empty: str = "No se identificaron elementos.") -> str:
    values = [str(item).strip() for item in items if str(item).strip()]
    if not values:
        return f"- {empty}"
    return "\n".join(f"- {value}" for value in values)


class ReportBuilder:
    """Construye un informe completo y reproducible."""

    def build(self, data: ReportInput) -> IntelligenceReport:
        generated_at = data.generated_at or datetime.now(tz=timezone.utc)
        if generated_at.tzinfo is None:
            generated_at = generated_at.replace(tzinfo=timezone.utc)

        evidence_payload = [entry.to_dict() for entry in data.evidence]
        sources_payload = [entry.to_dict() for entry in data.sources]
        evidence_sha = hashlib.sha256(_canonical(evidence_payload).encode("utf-8")).hexdigest()
        sources_sha = hashlib.sha256(_canonical(sources_payload).encode("utf-8")).hexdigest()

        payload: dict[str, Any] = {
            "report_version": "v1",
            "title": data.title,
            "mission_id": data.mission_id,
            "created_by": data.created_by,
            "generated_at": generated_at.astimezone(timezone.utc).isoformat(),
            "tlp": coerce_tlp(data.tlp).value,
            "sections": {
                "Executive Summary": data.executive_summary,
                "Key Judgments": [item.to_dict() for item in data.key_judgments],
                "Scope": data.scope,
                "Methodology": data.methodology,
                "Sources": sources_payload,
                "Evidence": evidence_payload,
                "Findings": list(data.findings),
                "Relationships": list(data.relationships),
                "Contradictions": list(data.contradictions),
                "Alternative Hypotheses": list(data.alternative_hypotheses),
                "Confidence": {
                    "note": "La confianza se expresa por componente (Almirantazgo), no como probabilidad única.",
                    "model_versions": dict(sorted(data.model_versions.items())),
                },
                "Limitations": list(data.limitations),
                "Intelligence Gaps": list(data.intelligence_gaps),
                "Recommendations": list(data.recommendations),
                "Annexes": {"model_versions": dict(sorted(data.model_versions.items()))},
            },
            "manifest": {
                "evidence_sha256": evidence_sha,
                "sources_sha256": sources_sha,
                "evidence_count": len(evidence_payload),
                "source_count": len(sources_payload),
                "model_versions": dict(sorted(data.model_versions.items())),
                "generated_at": generated_at.astimezone(timezone.utc).isoformat(),
            },
        }
        missing = [section for section in MANDATORY_SECTIONS if section not in payload["sections"]]
        if missing:
            raise ReportValidationError(f"Faltan secciones obligatorias: {missing}")
        digest = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
        payload["report_sha256"] = digest
        rendered = self.render_markdown(payload)
        return IntelligenceReport(payload=payload, rendered=rendered, report_sha256=digest)

    def render_markdown(self, payload: Mapping[str, Any]) -> str:
        sections = payload["sections"]
        lines: list[str] = [
            f"# {payload['title']}",
            "",
            f"> **Misión:** `{payload['mission_id']}` · **TLP:** `{payload['tlp']}` · "
            f"**Generado:** {payload['generated_at']}",
            f"> **Report SHA-256:** `{payload.get('report_sha256', '')}`",
            "",
            "## Executive Summary",
            "",
            str(sections["Executive Summary"]),
            "",
            "## Key Judgments",
            "",
        ]
        judgments = sections["Key Judgments"]
        if judgments:
            for item in judgments:
                lines.append(
                    f"- **[{item['assertion_type']}]** {item['text']} "
                    f"(_evidencia: {', '.join(item['evidence_ids']) or 'ninguna'}_)"
                )
        else:
            lines.append("- No se formularon juicios clave.")
        lines += ["", "## Scope", "", str(sections["Scope"]), "", "## Methodology", "", str(sections["Methodology"]), ""]
        lines += ["## Sources", ""]
        if sections["Sources"]:
            lines += [
                f"- `{item['source_id']}` — {item['name']} (fiabilidad {item['reliability']})"
                for item in sections["Sources"]
            ]
        else:
            lines.append("- No se registraron fuentes.")
        lines += ["", "## Evidence", ""]
        if sections["Evidence"]:
            lines += [
                f"- `{item['evidence_id']}` — SHA-256 `{item['sha256'][:16]}…` ({item['tlp']})"
                for item in sections["Evidence"]
            ]
        else:
            lines.append("- No se adjuntó evidencia.")
        lines += ["", "## Findings", "", _bullet(sections["Findings"])]
        lines += ["", "## Relationships", "", _bullet(sections["Relationships"])]
        lines += ["", "## Contradictions", "", _bullet(sections["Contradictions"], "No se detectaron contradicciones.")]
        lines += ["", "## Alternative Hypotheses", "", _bullet(sections["Alternative Hypotheses"])]
        lines += ["", "## Confidence", "", f"- {sections['Confidence']['note']}"]
        lines += ["", "## Limitations", "", _bullet(sections["Limitations"])]
        lines += ["", "## Intelligence Gaps", "", _bullet(sections["Intelligence Gaps"])]
        lines += ["", "## Recommendations", "", _bullet(sections["Recommendations"])]
        lines += [
            "",
            "## Annexes",
            "",
            f"- Evidence manifest SHA-256: `{payload['manifest']['evidence_sha256']}`",
            f"- Sources manifest SHA-256: `{payload['manifest']['sources_sha256']}`",
            f"- Model versions: `{payload['manifest']['model_versions']}`",
            "",
            "> Las recomendaciones y hipótesis no son hechos. La ausencia de evidencia "
            "no confirma una ausencia.",
        ]
        return "\n".join(lines)


__all__ = [
    "AssertionType",
    "EvidenceManifestEntry",
    "IntelligenceReport",
    "KeyJudgment",
    "MANDATORY_SECTIONS",
    "ReportBuilder",
    "ReportInput",
    "ReportValidationError",
    "SourceManifestEntry",
]
