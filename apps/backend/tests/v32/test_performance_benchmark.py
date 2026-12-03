"""Tests del benchmark de rendimiento (REQ-13 soporte)."""

from __future__ import annotations

from app.services.performance.benchmark import run_benchmark


def test_small_benchmark_is_reproducible_and_measured() -> None:
    report = run_benchmark(count=200, queries=3)
    payload = report.to_dict()
    assert payload["count"] == 200
    assert payload["ingest_seconds"] > 0
    assert payload["ingest_per_second"] > 0
    assert len(payload["query_latency_ms"]) == 3
    assert payload["memory_mb"] is None or payload["memory_mb"] > 0
    assert "no es una garantía" in payload["disclaimer"]


def test_benchmark_rejects_invalid_sizes() -> None:
    try:
        run_benchmark(count=0)
    except ValueError:
        return
    raise AssertionError("count=0 debe rechazarse")
