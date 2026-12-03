# OSINT NEXUS — Arquitectura v3.2

> Estado: **v3.2 en ejecución (2026-12-03)** · Baseline: `main` @ `a3b093a`
> Documento derivado de `SPEC.md`, `specs/SPEC-01..05`, `.factory/ARCHITECTURE.md`
> y de la auditoría forense en `docs/audit/`.

## 1. Principios

1. **Evidencia primero:** ninguna conclusión sin evidencia, procedencia y revisión.
2. **Separation of duties:** HERMES/ARACNE/ARGOS solo escriben el ledger; ATENEA es
   el único gatekeeper del grafo validado; DIRECTOR_CELL gobierna misiones.
3. **Humano en el loop:** correlaciones, fusiones, aprobaciones y difusión.
4. **Sin exposición de DB:** PostgreSQL, Neo4j y Redis en red interna sin puertos.
5. **Spec/Contract first:** código que contradice un contrato sellado se corrige o
   se abre una spec y se re-sella (nunca se edita en silencio).
6. **Abstención antes que alucinación:** RAG sin evidencia responde `abstained=true`.

## 2. Topología lógica

```text
Navegador ──HTTPS──► Nginx ──► Next.js (Command Center)
                                 │ /api/v1
                                 ▼
                          FastAPI (JWT / API Key M2M)
        ┌───────────────────────┼──────────────────────────┐
        ▼                       ▼                          ▼
 DIRECTOR_CELL             ATENEA (fusión)             Evidencia
 misiones/PIR/EEI          correlación/ER              Vault
 tasking/scheduler         Almirantazgo                hash chain
        │                       │                          │
        └──────────────┬────────┴──────────────┬───────────┘
                       ▼                       ▼
              PostgreSQL 16 + PostGIS     Neo4j 5 (compatibilidad)
              + pgvector (objetivo)       (backend por defecto actual)
                       ▲
                 Redis / Celery
```

## 3. Componentes implementados

| Componente | Paquete | Estado |
| :--- | :--- | :--- |
| DIRECTOR_CELL (estados, scheduler, DLQ, circuit breaker) | `app/services/missions` | Implementado v3.2, en memoria; adaptador Redis pendiente |
| Source Intelligence | `app/services/sources` | Implementado v3.2 |
| ATENEA fusión/Almirantazgo | `app/services/fusion` | Implementado v3.2 |
| Entity Resolution v4 | `app/services/entity_resolution` | Implementado v3.2 |
| SIGINT restringido | `app/services/sigint` | Implementado v3.2 con datos sintéticos |
| AI Orchestrator + guardrails | `app/services/ai` | Implementado v3.2; proveedores local/offline |
| Hybrid RAG / GraphRAG | `app/services/rag` | Implementado v3.2 en memoria |
| Data governance | `app/services/governance` | Implementado v3.2 |
| Reporting Engine | `app/services/reporting` | Implementado v3.2 (Markdown/JSON) |
| Interoperabilidad | `app/services/interop` | STIX 2.1, ATT&CK, GeoJSON |
| Evidence Vault | `app/services/evidence_vault` | Implementado v3.2 (memoria/JSONL) |
| API v3.2 | `app/api/v1/v32.py` | 18 operaciones aditivas |
| Command Center | `apps/frontend/src/components/command` | 12 vistas + shell |

## 4. Flujo de evidencia

```text
Fuente autorizada
  → captura de bytes
  → SHA-256 + metadatos canónicos
  → hash chain (prev_hash ‖ payload)
  → ledger append-only
  → extracción/propuesta (nunca modifica el original)
  → revisión humana
  → ATENEA aplica (solo propuesta aprobada)
  → grafo validado + auditoría
```

Un resultado vacío **no** se interpreta como ausencia confirmada. Una
republicación **no** cuenta como confirmación independiente.

## 5. Límites y decisiones abiertas

- **Neo4j sigue siendo el backend por defecto** (`GRAPH_BACKEND=neo4j`).
  `postgres`/`dual` responden 503 hasta completar TASK-42..44. No se elimina
  Neo4j sin paridad, migración, reconciliación, rendimiento, rollback y pruebas.
- **Persistencia de los servicios v3.2:** la API usa un gateway en proceso. Los
  adaptadores PostgreSQL para misiones/fuentes/vault/RAG son el siguiente paso;
  no se declara paridad de producción.
- **Claves de firma:** `VAULT_SIGNING_KEY` y `SIGINT_PSEUDONYM_KEY` deben venir de
  un gestor de secretos/KMS antes de producción. En desarrollo se genera una
  clave efímera para SIGINT; el manifiesto falla cerrado si falta la clave.
- **Frontend:** 12 vistas dedicadas; E2E Playwright y axe se ejecutan en CI, no se
  declaran verdes desde el host de auditoría.

## 6. ADRs

- **ADR-001:** PostgreSQL como fuente de verdad objetivo; Neo4j como proyección
  temporal/adaptador opcional.
- **ADR-002:** separación de capas de evidencia; corrección analítica no altera el
  original.
- **ADR-003:** el LLM no accede a SQL, secretos ni storage; herramientas con
  allowlist y esquema.
- **ADR-004:** ninguna correlación produce atribución automática.
- **ADR-005:** SIGINT solo telemetría legal de sensores propios/autorizados o
  datos sintéticos.
- **ADR-006:** endpoints v3.2 aditivos, sello provisional y ratificación humana.
- **ADR-007:** FastAPI 0.165.1 + Starlette 1.10.0 por CVEs; normalización de
  `route.path` en auditoría/métricas.
