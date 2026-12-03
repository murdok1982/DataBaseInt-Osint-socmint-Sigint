"""Hybrid RAG / GraphRAG (v3.2).

Pipeline: clasificación → permiso → recuperación híbrida → expansión de grafo →
filtro temporal/TLP → reranking → síntesis → verificación de citas → abstención.
"""

from app.services.rag.answer import (
    ExtractiveGenerator,
    RagAnswer,
    RagEngine,
    verify_citations,
)
from app.services.rag.index import (
    DocumentChunk,
    InMemoryIndex,
    RetrievalHit,
    classify_query,
)

__all__ = [
    "DocumentChunk",
    "ExtractiveGenerator",
    "InMemoryIndex",
    "RagAnswer",
    "RagEngine",
    "RetrievalHit",
    "classify_query",
    "verify_citations",
]
