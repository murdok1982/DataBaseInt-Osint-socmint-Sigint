#!/usr/bin/env python3
"""Benchmark de observables: 100k, 1M o 10M.

Uso:
    python scripts/benchmarks/observables_benchmark.py --count 100000 --queries 10

No se inventan resultados: el JSON de salida refleja la medición del hardware
actual. Si el equipo no soporta 10M, el comando fallará o tardará; se documenta.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "backend"))

from app.services.performance.benchmark import run_benchmark  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark reproducible de observables")
    parser.add_argument("--count", type=int, default=100_000)
    parser.add_argument("--queries", type=int, default=10)
    parser.add_argument("--output", type=pathlib.Path, default=None)
    args = parser.parse_args()
    report = run_benchmark(count=args.count, queries=args.queries)
    payload = json.dumps(report.to_dict(), indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
