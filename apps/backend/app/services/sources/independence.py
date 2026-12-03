"""Independencia de fuentes y detección de republicaciones.

Se agrupan referencias que comparten:

* **contenido canónico** (misma noticia reproducida),
* **fuente primaria declarada**,
* **clave de independencia** de la fuente (mismo propietario/editor).

El número de grupos resultante es el número de confirmaciones independientes
reales, no el número de URLs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

from app.services.sources.registry import SourceRegistry


@dataclass(frozen=True)
class ReportReference:
    """Referencia a un reporte/publicación de una fuente."""

    report_id: str
    source_id: str
    canonical_content_hash: str
    published_at: datetime
    primary_source_id: str = ""
    url: str = ""

    def __post_init__(self) -> None:
        if not (self.report_id or "").strip():
            raise ValueError("report_id es obligatorio.")
        if not (self.source_id or "").strip():
            raise ValueError("source_id es obligatorio.")
        if len((self.canonical_content_hash or "").strip()) < 8:
            raise ValueError("canonical_content_hash es obligatorio.")
        if self.published_at.tzinfo is None:
            object.__setattr__(
                self, "published_at", self.published_at.replace(tzinfo=timezone.utc)
            )


@dataclass(frozen=True)
class IndependenceCluster:
    """Grupo de referencias que representan un único origen independiente."""

    cluster_id: str
    source_ids: tuple[str, ...]
    report_ids: tuple[str, ...]
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "cluster_id": self.cluster_id,
            "source_ids": list(self.source_ids),
            "report_ids": list(self.report_ids),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class IndependenceReport:
    """Resultado del análisis de independencia de un corpus."""

    clusters: tuple[IndependenceCluster, ...]
    total_references: int
    duplicate_references: int
    republication_ratio: float
    warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def independent_count(self) -> int:
        return len(self.clusters)

    @property
    def effective_confirmations(self) -> int:
        """Confirmaciones independientes (alias explícito de ``independent_count``)."""
        return self.independent_count

    def to_dict(self) -> dict[str, object]:
        return {
            "independent_count": self.independent_count,
            "total_references": self.total_references,
            "duplicate_references": self.duplicate_references,
            "republication_ratio": round(self.republication_ratio, 3),
            "warnings": list(self.warnings),
            "clusters": [cluster.to_dict() for cluster in self.clusters],
        }


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}
        self.reason: dict[str, str] = {}

    def add(self, item: str) -> None:
        self.parent.setdefault(item, item)

    def find(self, item: str) -> str:
        self.add(item)
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != item:
            parent = self.parent[item]
            self.parent[item] = root
            item = parent
        return root

    def union(self, left: str, right: str, *, reason: str) -> None:
        root_left = self.find(left)
        root_right = self.find(right)
        if root_left == root_right:
            self.reason.setdefault(root_left, reason)
            return
        self.parent[root_right] = root_left
        self.reason.setdefault(root_left, reason)


def compute_independence(
    references: Iterable[ReportReference],
    registry: Optional[SourceRegistry] = None,
    *,
    known_sources_only: bool = False,
) -> IndependenceReport:
    """Agrupa referencias por origen independiente.

    :param registry: si se aporta, se usa ``independence_key`` y se validan las
        fuentes conocidas.
    :param known_sources_only: si es ``True``, descarta referencias de fuentes
        no registradas (fail-closed para producción).
    """
    refs = list(references)
    if not refs:
        return IndependenceReport((), 0, 0, 0.0, ("EMPTY_CORPUS",))
    if known_sources_only and registry is not None:
        refs = [ref for ref in refs if registry.get(ref.source_id) is not None]
        if not refs:
            return IndependenceReport((), 0, 0, 0.0, ("NO_KNOWN_SOURCES",))

    uf = _UnionFind()
    warnings: set[str] = set()
    sources: set[str] = set()
    content_sources: dict[str, list[str]] = {}

    for ref in refs:
        uf.add(ref.source_id)
        sources.add(ref.source_id)
        content_sources.setdefault(ref.canonical_content_hash, []).append(ref.source_id)
        if registry is not None:
            source = registry.get(ref.source_id)
            if source is None:
                warnings.add("UNKNOWN_SOURCE")
            if ref.primary_source_id:
                if registry.get(ref.primary_source_id) is None:
                    warnings.add("UNKNOWN_PRIMARY_SOURCE")
                else:
                    uf.union(
                        ref.source_id,
                        ref.primary_source_id,
                        reason=f"primary_source:{ref.primary_source_id}",
                    )

    if registry is not None:
        by_key: dict[str, str] = {}
        for source_id in sources:
            source = registry.get(source_id)
            if source is None:
                continue
            key = source.independence_key.strip().lower()
            if key in by_key and by_key[key] != source_id:
                uf.union(
                    source_id,
                    by_key[key],
                    reason=f"independence_key:{key}",
                )
                warnings.add("SHARED_INDEPENDENCE_KEY")
            else:
                by_key[key] = source_id

    for content_hash, source_ids in content_sources.items():
        for other in source_ids[1:]:
            uf.union(
                source_ids[0],
                other,
                reason=f"shared_content:{content_hash[:12]}",
            )
        if len(set(source_ids)) > 1:
            warnings.add("SHARED_CONTENT")

    grouped: dict[str, list[ReportReference]] = {}
    for ref in refs:
        grouped.setdefault(uf.find(ref.source_id), []).append(ref)

    clusters: list[IndependenceCluster] = []
    for index, (root, cluster_refs) in enumerate(
        sorted(grouped.items(), key=lambda item: item[0]), start=1
    ):
        cluster_sources = tuple(sorted({ref.source_id for ref in cluster_refs}))
        cluster_reports = tuple(sorted(ref.report_id for ref in cluster_refs))
        clusters.append(
            IndependenceCluster(
                cluster_id=f"IND-{index:03d}",
                source_ids=cluster_sources,
                report_ids=cluster_reports,
                reason=uf.reason.get(root, "single_source"),
            )
        )

    duplicates = max(0, len(refs) - len(clusters))
    ratio = duplicates / len(refs) if refs else 0.0
    if duplicates:
        warnings.add("REPUBLICATIONS_DETECTED")
    return IndependenceReport(
        clusters=tuple(clusters),
        total_references=len(refs),
        duplicate_references=duplicates,
        republication_ratio=ratio,
        warnings=tuple(sorted(warnings)),
    )


__all__ = [
    "IndependenceCluster",
    "IndependenceReport",
    "ReportReference",
    "compute_independence",
]
