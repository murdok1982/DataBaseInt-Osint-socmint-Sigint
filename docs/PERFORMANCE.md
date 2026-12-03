# Performance Engineering

## 1. Metodología

`app/services/performance/benchmark.py` mide:

- ingesta de observables sintéticos en memoria (obs/s);
- latencia de búsqueda por prefijo de hash (ms);
- memoria máxima del proceso (RSS);
- versión de Python y plataforma.

El CLI `scripts/benchmarks/observables_benchmark.py` acepta `--count 100000`,
`--count 1000000` o `--count 10000000`. **No se extrapolan resultados**: el JSON
refleja el hardware y la ejecución reales.

```bash
python scripts/benchmarks/observables_benchmark.py --count 100000 --queries 10
python scripts/benchmarks/observables_benchmark.py --count 1000000 --queries 10
```

## 2. Muestra local (no representativa de producción)

Ejecución de humo con 2.000 observables en el host de auditoría (Python 3.14.10,
Linux): ingesta ≈ 364.000 obs/s, latencia media de búsqueda ≈ 0,18 ms, RSS ≈ 22 MB.
Es una medición **in-memory**; no incluye PostgreSQL, PostGIS, pgvector ni red.

## 3. Objetivos de ingeniería

| Área | Objetivo | Estado |
| :--- | :--- | :--- |
| Ingesta | batch + deduplicación + backpressure | Parcial |
| Consultas | paginación por cursor e índices | Parcial |
| Correlación | lotes + límites de profundidad | Implementado con límites |
| RAG | top-k, reranking, caché controlada | Parcial (in-memory) |
| Memoria | límites por consulta | Parcial |

## 4. Limitaciones documentadas

- No se ejecutaron 100k/1M/10M en PostgreSQL real en este host.
- No hay pruebas de carga, concurrencia ni HA.
- Los benchmarks de GraphRAG/pgvector requieren Docker/PostGIS; se ejecutan en CI
  o en un entorno de staging aprobado.
- Un resultado no medido se marca `NOT_EXECUTED`, no se estima.
