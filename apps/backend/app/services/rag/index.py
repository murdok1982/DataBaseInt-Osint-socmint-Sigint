"""Índice híbrido BM25 + vector + grafo con filtros de permiso y tiempo."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Optional

from app.services.governance.tlp import TLP, can_read, coerce_tlp

_TOKEN = re.compile(r"[a-z0-9áéíóúüñ]+", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in _TOKEN.finditer(text or "")]


def classify_query(query: str) -> str:
    """Clasificación simple y explicable del tipo de consulta."""
    text = (query or "").lower()
    if any(word in text for word in ("cuándo", "when", "fecha", "timeline", "periodo")):
        return "TEMPORAL"
    if any(word in text for word in ("dónde", "where", "ubicación", "mapa", "coord")):
        return "GEOINT"
    if any(word in text for word in ("relación", "relacionado", "conecta", "grafo", "vínculo")):
        return "RELATIONAL"
    return "FACTUAL"


@dataclass(frozen=True)
class DocumentChunk:
    """Fragmento de evidencia indexado."""

    chunk_id: str
    text: str
    evidence_id: str
    mission_id: str = ""
    tlp: TLP = TLP.GREEN
    timestamp: Optional[datetime] = None
    embedding: tuple[float, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not (self.chunk_id or "").strip():
            raise ValueError("chunk_id es obligatorio.")
        if not (self.evidence_id or "").strip():
            raise ValueError("evidence_id es obligatorio para citar.")
        if not (self.text or "").strip():
            raise ValueError("El texto del chunk no puede estar vacío.")
        coerce_tlp(self.tlp)
        if self.timestamp and self.timestamp.tzinfo is None:
            object.__setattr__(
                self, "timestamp", self.timestamp.replace(tzinfo=timezone.utc)
            )


@dataclass(frozen=True)
class RetrievalHit:
    """Resultado recuperado con su desglose de puntuación."""

    chunk: DocumentChunk
    score: float
    reasons: Mapping[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "chunk_id": self.chunk.chunk_id,
            "evidence_id": self.chunk.evidence_id,
            "text": self.chunk.text,
            "score": round(self.score, 4),
            "reasons": {key: round(value, 4) for key, value in self.reasons.items()},
            "tlp": self.chunk.tlp.value,
        }


def _cosine(left: Iterable[float], right: Iterable[float]) -> float:
    a, b = tuple(left), tuple(right)
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def _normalize(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    maximum = max(scores.values())
    if maximum <= 0:
        return {key: 0.0 for key in scores}
    return {key: value / maximum for key, value in scores.items()}


class InMemoryIndex:
    """Índice en memoria; en producción se respalda en PostgreSQL/pgvector."""

    def __init__(self) -> None:
        self._chunks: dict[str, DocumentChunk] = {}
        self._edges: dict[str, set[str]] = {}

    def add_chunk(self, chunk: DocumentChunk) -> DocumentChunk:
        if chunk.chunk_id in self._chunks:
            raise ValueError(f"Chunk duplicado: {chunk.chunk_id}")
        self._chunks[chunk.chunk_id] = chunk
        return chunk

    def add_edge(self, left_id: str, right_id: str) -> None:
        if left_id not in self._chunks or right_id not in self._chunks:
            raise KeyError("Los chunks de la arista deben existir.")
        self._edges.setdefault(left_id, set()).add(right_id)
        self._edges.setdefault(right_id, set()).add(left_id)

    def chunks(self) -> list[DocumentChunk]:
        return list(self._chunks.values())

    def get(self, chunk_id: str) -> DocumentChunk | None:
        return self._chunks.get(chunk_id)

    # --- filtros -----------------------------------------------------
    def _filter(
        self,
        *,
        mission_id: str,
        clearance: TLP | str,
        as_of: Optional[datetime],
        metadata_filter: Optional[Mapping[str, Any]],
    ) -> list[DocumentChunk]:
        visible: list[DocumentChunk] = []
        for chunk in self._chunks.values():
            if mission_id and chunk.mission_id and chunk.mission_id != mission_id:
                continue
            if not can_read(clearance, chunk.tlp):
                continue
            if as_of and chunk.timestamp and chunk.timestamp > as_of:
                continue
            if metadata_filter and any(
                str(chunk.metadata.get(key)) != str(value)
                for key, value in metadata_filter.items()
            ):
                continue
            visible.append(chunk)
        return visible

    # --- recuperación -----------------------------------------------
    def bm25(
        self, query: str, chunks: Iterable[DocumentChunk], *, k1: float = 1.5, b: float = 0.75
    ) -> dict[str, float]:
        items = list(chunks)
        terms = tokenize(query)
        if not items or not terms:
            return {}
        documents = [tokenize(chunk.text) for chunk in items]
        average_length = sum(len(doc) for doc in documents) / len(documents)
        document_frequency: dict[str, int] = {}
        for document in documents:
            for term in set(document):
                document_frequency[term] = document_frequency.get(term, 0) + 1
        scores: dict[str, float] = {}
        for chunk, document in zip(items, documents):
            length = len(document)
            score = 0.0
            for term in terms:
                frequency = document.count(term)
                if frequency == 0:
                    continue
                df = document_frequency[term]
                idf = math.log(1 + (len(documents) - df + 0.5) / (df + 0.5))
                denominator = frequency + k1 * (1 - b + b * length / (average_length or 1))
                score += idf * (frequency * (k1 + 1)) / denominator
            if score:
                scores[chunk.chunk_id] = score
        return scores

    def vector(
        self,
        embedding: Iterable[float],
        chunks: Iterable[DocumentChunk],
    ) -> dict[str, float]:
        return {
            chunk.chunk_id: _cosine(embedding, chunk.embedding)
            for chunk in chunks
            if chunk.embedding
        }

    def graph_scores(
        self, seeds: Iterable[str], *, depth: int = 1
    ) -> dict[str, float]:
        weights: dict[str, float] = {}
        frontier = {seed: 1.0 for seed in seeds}
        for level in range(1, max(0, depth) + 1):
            next_frontier: dict[str, float] = {}
            for node, weight in frontier.items():
                for neighbor in self._edges.get(node, ()):
                    value = weight * 0.5
                    if value > weights.get(neighbor, 0.0):
                        weights[neighbor] = value
                        next_frontier[neighbor] = value
            frontier = next_frontier
            if not frontier:
                break
        return weights

    def hybrid_search(
        self,
        query: str,
        *,
        mission_id: str = "",
        clearance: TLP | str = TLP.CLEAR,
        embedding: Optional[Iterable[float]] = None,
        as_of: Optional[datetime] = None,
        metadata_filter: Optional[Mapping[str, Any]] = None,
        top_k: int = 10,
        graph_depth: int = 1,
    ) -> list[RetrievalHit]:
        """Combina BM25, vector y grafo con filtros de permiso/TLP/tiempo."""
        visible = self._filter(
            mission_id=mission_id,
            clearance=clearance,
            as_of=as_of,
            metadata_filter=metadata_filter,
        )
        if not visible:
            return []
        lexical = _normalize(self.bm25(query, visible))
        vectors = _normalize(self.vector(embedding, visible)) if embedding is not None else {}
        seed_ids = [
            chunk_id
            for chunk_id, _ in sorted(
                {**lexical, **vectors}.items(), key=lambda item: item[1], reverse=True
            )[:5]
        ]
        graph = _normalize(self.graph_scores(seed_ids, depth=graph_depth))

        has_vector = bool(vectors)
        weights = {"bm25": 0.55, "vector": 0.35, "graph": 0.10} if has_vector else {
            "bm25": 0.85,
            "vector": 0.0,
            "graph": 0.15,
        }
        hits: list[RetrievalHit] = []
        for chunk in visible:
            reasons = {
                "bm25": weights["bm25"] * lexical.get(chunk.chunk_id, 0.0),
                "vector": weights["vector"] * vectors.get(chunk.chunk_id, 0.0),
                "graph": weights["graph"] * graph.get(chunk.chunk_id, 0.0),
            }
            score = sum(reasons.values())
            if score > 0:
                hits.append(RetrievalHit(chunk=chunk, score=score, reasons=reasons))
        hits.sort(key=lambda hit: (-hit.score, hit.chunk.chunk_id))
        return hits[: max(0, top_k)]


__all__ = [
    "DocumentChunk",
    "InMemoryIndex",
    "RetrievalHit",
    "classify_query",
    "tokenize",
]
