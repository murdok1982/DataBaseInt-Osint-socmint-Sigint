"""Tests de Hybrid RAG / GraphRAG (REQ-10, AC-17, AC-18)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services.governance.tlp import TLP
from app.services.rag.answer import ExtractiveGenerator, RagEngine, verify_citations
from app.services.rag.index import DocumentChunk, InMemoryIndex, classify_query, tokenize

NOW = datetime(2026, 10, 1, tzinfo=timezone.utc)


def _index() -> InMemoryIndex:
    index = InMemoryIndex()
    index.add_chunk(
        DocumentChunk(
            chunk_id="c-1",
            text="ACME organizó una reunión en Madrid el 3 de octubre.",
            evidence_id="ev-acme",
            mission_id="m-1",
            tlp=TLP.GREEN,
            timestamp=NOW,
            embedding=(1.0, 0.0, 0.0),
        )
    )
    index.add_chunk(
        DocumentChunk(
            chunk_id="c-2",
            text="Un dominio de ACME aparece en el certificado TLS.",
            evidence_id="ev-domain",
            mission_id="m-1",
            tlp=TLP.AMBER,
            timestamp=NOW + timedelta(days=1),
            embedding=(0.9, 0.1, 0.0),
        )
    )
    index.add_chunk(
        DocumentChunk(
            chunk_id="c-3",
            text="Otra organización distinta aparece en el registro público.",
            evidence_id="ev-other",
            mission_id="m-2",
            tlp=TLP.GREEN,
            timestamp=NOW,
            embedding=(0.0, 1.0, 0.0),
        )
    )
    index.add_edge("c-1", "c-2")
    return index


class FabricatedCitationGenerator:
    def generate(self, query: str, hits: object) -> str:
        return "ACME existe y tiene una sede [ev-inventada]."


class EmptyGenerator:
    def generate(self, query: str, hits: object) -> str:
        return ""


def test_no_evidence_abstains() -> None:
    engine = RagEngine(InMemoryIndex())
    answer = engine.answer("¿Quién es ACME?", mission_id="m-1", clearance=TLP.RED)
    assert answer.abstained is True
    assert answer.citations == ()
    assert "No hay evidencia verificable" in answer.answer
    assert answer.confidence is None


def test_grounded_answer_has_valid_citations() -> None:
    engine = RagEngine(_index())
    answer = engine.answer("ACME Madrid", mission_id="m-1", clearance=TLP.RED)
    assert answer.abstained is False
    assert "ev-acme" in answer.citations
    assert answer.invalid_citations == ()
    assert answer.unsupported_claims == ()
    assert answer.confidence is None
    assert answer.evidence_count >= 1


def test_fabricated_citation_is_removed_and_answer_abstains() -> None:
    engine = RagEngine(_index())
    answer = engine.answer(
        "ACME",
        mission_id="m-1",
        clearance=TLP.RED,
        generator=FabricatedCitationGenerator(),
    )
    assert answer.abstained is True
    assert "ev-inventada" not in answer.answer
    assert answer.invalid_citations == ("ev-inventada",)
    assert answer.citations == ()
    assert answer.unsupported_claims


def test_empty_generation_abstains() -> None:
    engine = RagEngine(_index())
    answer = engine.answer(
        "ACME", mission_id="m-1", clearance=TLP.RED, generator=EmptyGenerator()
    )
    assert answer.abstained is True


def test_tlp_clearance_filters_amber_for_viewer() -> None:
    index = _index()
    engine = RagEngine(index)
    answer = engine.answer("certificado TLS", mission_id="m-1", clearance=TLP.GREEN)
    assert all(citation != "ev-domain" for citation in answer.citations)
    # El chunk AMBER no es visible, pero el GREEN puede serlo.
    assert "ev-domain" not in answer.answer


def test_mission_filter_isolates_other_missions() -> None:
    engine = RagEngine(_index())
    answer = engine.answer("registro público", mission_id="m-1", clearance=TLP.RED)
    assert "ev-other" not in answer.citations


def test_temporal_filter_as_of_excludes_future_chunks() -> None:
    engine = RagEngine(_index())
    answer = engine.answer(
        "certificado TLS",
        mission_id="m-1",
        clearance=TLP.RED,
        as_of=NOW,
    )
    assert "ev-domain" not in answer.citations


def test_bm25_prefers_relevant_chunk() -> None:
    index = _index()
    hits = index.hybrid_search("certificado TLS", mission_id="m-1", clearance=TLP.RED)
    assert hits[0].chunk.chunk_id == "c-2"
    assert "bm25" in hits[0].reasons


def test_graph_expansion_adds_related_chunk() -> None:
    index = _index()
    hits = index.hybrid_search(
        "Madrid", mission_id="m-1", clearance=TLP.RED, graph_depth=1
    )
    ids = {hit.chunk.chunk_id for hit in hits}
    assert "c-1" in ids
    assert "c-2" in ids


def test_verify_citations_maps_chunk_ids() -> None:
    hits = _index().hybrid_search("ACME", mission_id="m-1", clearance=TLP.RED)
    verification = verify_citations("Hecho [c-1] y hecho [ev-domain] [falsa].", hits)
    assert "ev-acme" in verification.cited
    assert "ev-domain" in verification.cited
    assert "falsa" in verification.invalid
    assert "[cita no verificada]" in verification.sanitized_text


def test_classify_query_and_tokenize() -> None:
    assert classify_query("¿Cuándo ocurrió?") == "TEMPORAL"
    assert classify_query("¿Dónde está?") == "GEOINT"
    assert classify_query("¿Qué relación hay?") == "RELATIONAL"
    assert classify_query("¿Quién es ACME?") == "FACTUAL"
    assert tokenize("ACME, Madrid 2026") == ["acme", "madrid", "2026"]
