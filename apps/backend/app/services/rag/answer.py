"""Síntesis RAG con citas verificables y abstención."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Mapping, Optional, Protocol

from app.services.governance.tlp import TLP, most_restrictive
from app.services.rag.index import (
    InMemoryIndex,
    RetrievalHit,
    classify_query,
)

_CITATION = re.compile(r"\[([^\[\]\n]{1,120})\]")


class Generator(Protocol):
    """Generador de texto a partir de evidencia recuperada."""

    def generate(self, query: str, hits: Iterable[RetrievalHit]) -> str: ...


class ExtractiveGenerator:
    """Generador determinista que cita fragmentos literales (sin LLM)."""

    def generate(self, query: str, hits: Iterable[RetrievalHit]) -> str:
        items = list(hits)[:3]
        if not items:
            return ""
        parts = [
            f"La evidencia recuperada indica: {hit.chunk.text[:240].strip()} "
            f"[{hit.chunk.evidence_id}]."
            for hit in items
        ]
        return " ".join(parts)


@dataclass(frozen=True)
class CitationVerification:
    valid: bool
    cited: tuple[str, ...]
    invalid: tuple[str, ...]
    sanitized_text: str

    def to_dict(self) -> dict[str, object]:
        return {
            "valid": self.valid,
            "cited": list(self.cited),
            "invalid": list(self.invalid),
            "sanitized_text": self.sanitized_text,
        }


def verify_citations(
    text: str, hits: Iterable[RetrievalHit]
) -> CitationVerification:
    """Verifica que cada cita exista en la evidencia recuperada.

    Una cita a un ``chunk_id`` se normaliza a su ``evidence_id``. Las citas
    inexistentes se sustituyen por ``[cita no verificada]``.
    """
    evidence_ids = {hit.chunk.evidence_id for hit in hits}
    chunk_to_evidence = {hit.chunk.chunk_id: hit.chunk.evidence_id for hit in hits}
    cited: set[str] = set()
    invalid: set[str] = set()

    def replace(match: re.Match[str]) -> str:
        token = match.group(1).strip()
        canonical = token[3:].strip() if token.lower().startswith("ev:") else token
        if canonical in evidence_ids:
            cited.add(canonical)
            return f"[{canonical}]"
        if canonical in chunk_to_evidence:
            cited.add(chunk_to_evidence[canonical])
            return f"[{chunk_to_evidence[canonical]}]"
        invalid.add(token)
        return "[cita no verificada]"

    sanitized = _CITATION.sub(replace, text or "")
    return CitationVerification(
        valid=bool(cited) and not invalid,
        cited=tuple(sorted(cited)),
        invalid=tuple(sorted(invalid)),
        sanitized_text=sanitized,
    )


@dataclass(frozen=True)
class RagAnswer:
    """Respuesta fundamentada; ``confidence`` es ``None`` por diseño."""

    answer: str
    abstained: bool
    query_type: str
    citations: tuple[str, ...]
    invalid_citations: tuple[str, ...]
    unsupported_claims: tuple[str, ...]
    contradictions: tuple[str, ...]
    evidence_count: int
    evidence_strength: Mapping[str, Any]
    confidence: Optional[float] = None

    def to_dict(self) -> dict[str, object]:
        return {
            "answer": self.answer,
            "abstained": self.abstained,
            "query_type": self.query_type,
            "citations": list(self.citations),
            "invalid_citations": list(self.invalid_citations),
            "unsupported_claims": list(self.unsupported_claims),
            "contradictions": list(self.contradictions),
            "evidence_count": self.evidence_count,
            "evidence_strength": dict(self.evidence_strength),
            "confidence": None,
        }


_ABSTENTION = (
    "No hay evidencia verificable suficiente para responder. "
    "No se generan fuentes ni relaciones."
)


def _unsupported_claims(text: str) -> tuple[str, ...]:
    """Detecta tramos sin cita válida; una cita cubre el tramo que la precede."""
    claims: list[str] = []
    buffer = ""
    for part in re.split(r"(\[[^\[\]\n]{1,120}\])", text or ""):
        if part.startswith("[") and part.endswith("]"):
            if part.strip() == "[cita no verificada]" and buffer.strip():
                claims.append(buffer.strip()[:300])
            elif "[cita no verificada]" in buffer:
                claims.append(buffer.strip()[:300])
            buffer = ""
            continue
        buffer += part
    if len(buffer.split()) >= 4 or "[cita no verificada]" in buffer:
        claims.append(buffer.strip()[:300])
    return tuple(claim for claim in claims if claim)


class RagEngine:
    """Responde con recuperación híbrida y verificación estricta de citas."""

    def __init__(
        self,
        index: InMemoryIndex,
        *,
        generator: Optional[Generator] = None,
    ) -> None:
        self.index = index
        self.generator = generator or ExtractiveGenerator()

    def answer(
        self,
        query: str,
        *,
        mission_id: str = "",
        clearance: TLP | str = TLP.CLEAR,
        as_of: Optional[datetime] = None,
        embedding: Optional[Iterable[float]] = None,
        metadata_filter: Optional[Mapping[str, Any]] = None,
        top_k: int = 5,
        generator: Optional[Generator] = None,
    ) -> RagAnswer:
        query_type = classify_query(query)
        hits = self.index.hybrid_search(
            query,
            mission_id=mission_id,
            clearance=clearance,
            embedding=embedding,
            as_of=as_of,
            metadata_filter=metadata_filter,
            top_k=top_k,
        )
        if not hits:
            return RagAnswer(
                answer=_ABSTENTION,
                abstained=True,
                query_type=query_type,
                citations=(),
                invalid_citations=(),
                unsupported_claims=(),
                contradictions=(),
                evidence_count=0,
                evidence_strength={"hits": 0, "max_tlp": None, "top_score": 0.0},
            )

        generated = (generator or self.generator).generate(query, hits)
        verification = verify_citations(generated, hits)
        if not verification.cited:
            return RagAnswer(
                answer=_ABSTENTION,
                abstained=True,
                query_type=query_type,
                citations=(),
                invalid_citations=verification.invalid,
                unsupported_claims=_unsupported_claims(verification.sanitized_text),
                contradictions=_contradictions(hits),
                evidence_count=len({hit.chunk.evidence_id for hit in hits}),
                evidence_strength=_strength(hits, query_type),
            )

        unsupported = _unsupported_claims(verification.sanitized_text)
        return RagAnswer(
            answer=verification.sanitized_text,
            abstained=False,
            query_type=query_type,
            citations=verification.cited,
            invalid_citations=verification.invalid,
            unsupported_claims=unsupported,
            contradictions=_contradictions(hits),
            evidence_count=len({hit.chunk.evidence_id for hit in hits}),
            evidence_strength=_strength(hits, query_type),
        )


def _contradictions(hits: list[RetrievalHit]) -> tuple[str, ...]:
    found: set[str] = set()
    for hit in hits:
        contradicts = hit.chunk.metadata.get("contradicts")
        if isinstance(contradicts, (list, tuple, set)):
            found.update(str(item) for item in contradicts)
        if hit.chunk.metadata.get("contradiction") is True:
            found.add(hit.chunk.evidence_id)
    return tuple(sorted(found))


def _strength(hits: list[RetrievalHit], query_type: str) -> dict[str, Any]:
    tlps = [hit.chunk.tlp for hit in hits]
    return {
        "hits": len(hits),
        "distinct_evidence": len({hit.chunk.evidence_id for hit in hits}),
        "top_score": round(hits[0].score, 4),
        "max_tlp": most_restrictive(tlps).value,
        "query_type": query_type,
        "disclaimer": "La recuperación no es una probabilidad de verdad.",
    }


__all__ = [
    "CitationVerification",
    "ExtractiveGenerator",
    "Generator",
    "RagAnswer",
    "RagEngine",
    "verify_citations",
]
