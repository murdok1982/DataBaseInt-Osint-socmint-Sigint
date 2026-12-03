# ADR-001 — PostgreSQL 16 + PostGIS + pgvector como fuente de verdad

- **Estado:** Aceptado (transición controlada)
- **Fecha:** 2026-12-03
- **Contexto:** Neo4j es el backend operativo por defecto, pero el contrato v3.1
  ya define capas relacionales, RLS, PostGIS y pgvector. Mantener dos escrituras
  silenciosas divergentes es inaceptable.

## Decisión

PostgreSQL 16 + PostGIS + pgvector será la fuente de verdad objetivo. Neo4j
queda como proyección de lectura/adaptador opcional durante la transición.
`GRAPH_BACKEND=neo4j|postgres|dual`; `dual` es transitorio y exige reconciliación.

## Consecuencias

- No se elimina Neo4j hasta demostrar paridad funcional, migración íntegra,
  reconciliación, rendimiento, rollback probado y compatibilidad de consumidores.
- `postgres`/`dual` responden 503 hasta completar el cutover.
- Cualquier migración de datos requiere backup verificado y aprobación humana.
- El DDL se mantiene byte a byte entre migración y contrato sellado.

## Verificación

`tests/v3/db` (Testcontainers), `scripts/audit_sdd.py` (sincronía DDL) y
`docs/audit/IMPLEMENTATION_MATRIX.md`.
