"""Benchmark reproducible de observables (sin resultados inventados)."""

from __future__ import annotations

import hashlib
import platform
import sys
import time
from dataclasses import dataclass, field
from typing import Iterable


@dataclass(frozen=True)
class BenchmarkReport:
    """Resultado medido en el hardware donde se ejecutó."""

    count: int
    ingest_seconds: float
    query_count: int
    query_latencies_ms: tuple[float, ...]
    memory_mb: float | None
    python: str
    platform: str
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ingest_per_second(self) -> float:
        return self.count / self.ingest_seconds if self.ingest_seconds > 0 else 0.0

    def to_dict(self) -> dict[str, object]:
        return {
            "count": self.count,
            "ingest_seconds": round(self.ingest_seconds, 4),
            "ingest_per_second": round(self.ingest_per_second, 2),
            "queries": self.query_count,
            "query_latency_ms": [round(value, 4) for value in self.query_latencies_ms],
            "mean_query_latency_ms": (
                round(sum(self.query_latencies_ms) / len(self.query_latencies_ms), 4)
                if self.query_latencies_ms
                else None
            ),
            "memory_mb": round(self.memory_mb, 2) if self.memory_mb is not None else None,
            "python": self.python,
            "platform": self.platform,
            "notes": list(self.notes),
            "disclaimer": "Medición local; no es una garantía de producción. No se inventan cifras.",
        }


def _memory_mb() -> float | None:
    try:
        import resource  # type: ignore[import-not-found]

        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Linux devuelve KiB; macOS bytes.
        return usage / 1024.0 if sys.platform != "darwin" else usage / (1024.0 * 1024.0)
    except Exception:  # pragma: no cover - plataformas sin resource
        return None


def _observable(index: int) -> dict[str, object]:
    """Observable sintético; usa hash con prefijo para no contener PII."""
    token = hashlib.sha256(f"synthetic-observable-{index}".encode("utf-8")).hexdigest()
    return {
        "observable_id": f"obs-{index:012d}",
        "value_hash": token,
        "kind": "DOMAIN" if index % 3 == 0 else "IP" if index % 3 == 1 else "ASN",
        "discipline": "OSINT",
        "confidence": 50,
    }


def run_benchmark(
    *,
    count: int = 100_000,
    queries: int = 10,
    probe: str = "synthetic-observable-50000",
) -> BenchmarkReport:
    """Mide ingesta en memoria y búsqueda por prefijo de hash."""
    if count < 1 or queries < 1:
        raise ValueError("count y queries deben ser >= 1.")
    records: dict[str, dict[str, object]] = {}
    started = time.perf_counter()
    for index in range(count):
        record = _observable(index)
        records[str(record["observable_id"])] = record
    ingest_seconds = time.perf_counter() - started

    probe_hash = hashlib.sha256(probe.encode("utf-8")).hexdigest()[:16]
    latencies: list[float] = []
    for _ in range(queries):
        query_started = time.perf_counter()
        sum(1 for record in records.values() if str(record["value_hash"]).startswith(probe_hash))
        latencies.append((time.perf_counter() - query_started) * 1000.0)

    notes = [
        "Benchmark in-memory; no incluye PostgreSQL/PostGIS/pgvector.",
        "Para 1M/10M se requiere hardware con memoria suficiente; no se extrapolan resultados.",
    ]
    return BenchmarkReport(
        count=count,
        ingest_seconds=ingest_seconds,
        query_count=queries,
        query_latencies_ms=tuple(latencies),
        memory_mb=_memory_mb(),
        python=platform.python_version(),
        platform=platform.platform(),
        notes=tuple(notes),
    )


__all__ = ["BenchmarkReport", "run_benchmark"]
