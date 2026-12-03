# ARCHITECTURE AS-IS — Auditoría forense (FASE 0)

> Baseline: `main` @ `a3b093a` · Fecha: 2026-12-03 · Auditor: Orquestador SDD
> Alcance: código, contratos, specs, CI, despliegue y tests presentes en el repositorio.
> Método: lectura estática + ejecución de suites + inspección de workflows. Sin Docker en el host de auditoría.

## 1. Veredicto ejecutivo

El repositorio **no es una colección de scripts**: es una plataforma OSINT v3.1 funcional, con backend FastAPI, frontend Next.js, agente M2M, harness HERMES, contrato PostgreSQL v3.1 y una suite de 472 tests de backend. Sin embargo, **todavía no es la célula multi-INT completa de OSINT NEXUS 3.2**:

- El backend operativo sigue siendo **Neo4j-first** (`GRAPH_BACKEND=neo4j` por defecto). PostgreSQL 16 + PostGIS + pgvector existe como contrato/migración y repositorio v3.1, pero el **dual-write y el cutover no están implementados**.
- Existen **HERMES** (harness) e **Informante IA**; **no existen** como servicios desplegables `ARACNE`, `ARGOS`, `ATENEA`, `DIRECTOR_CELL`, el motor de fuentes, el motor SIGINT, el orquestador de IA, el RAG híbrido, el gobierno de datos ni el motor de informes.
- La UI cubre grafo, dossier, análisis, coherencia, ingesta, búsqueda, mapa y propuestas, pero **no tiene las 16 vistas** del Intelligence Command Center ni rutas dedicadas de misión/evidencia/fuentes/agentes/auditoría.
- La cadena de custodia tiene evidencia y atestación HMAC de decisiones, pero **no una hash chain verificable de extremo a extremo** en el camino de lectura.
- El pipeline de CI tiene **6 jobs** y buena cobertura, pero el job de contratos no instala sus dependencias y `pip-audit` detecta 10 avisos en Starlette 1.0.0.

## 2. Topología real observada

```text
Navegador
  │  HTTPS (Nginx, TLS)
  ▼
Next.js 15 (apps/frontend) ── /api/v1 ──► FastAPI (apps/backend)
                                              │
                    ┌─────────────────────────┼─────────────────────────┐
                    ▼                         ▼                         ▼
             Neo4j 5 Enterprise        PostgreSQL 16              Redis 7
             (backend por defecto)     (v3.1, RLS/PostGIS)        (cola/caché)
                    ▲                         ▲
                    │                         │
             GraphRepository          postgres_v31_repository
                    ▲
        ┌───────────┴────────────┐
        │                        │
  Celery worker            Informant Agent (M2M)
  (ingesta NLP)            (preflight + reportes)
                                 │
                          HERMES harness
                    (gateway, idempotencia, OPSEC)
```

**Lo que realmente está cableado:** autenticación JWT/API Key, RBAC, grafo Neo4j, ingesta de informes, extracción NLP con LLM, coherencia Humano-IA, búsqueda GraphRAG textual, análisis/PIR, propuestas v3.1, evidencia v3.1, correlación SIGINT/SOCMINT v3.1 y frontend.

**Lo que existe pero no está desplegado como servicio:** PostgreSQL v3.1 (contrato + migración + repositorio + tests), HERMES (harness aislado), `scripts/migrate/neo4j_to_pg.py` (ETL preparado, cutover no ejecutado).

**Lo que solo está documentado o es parcial:** ARACNE, ARGOS, ATENEA, DIRECTOR_CELL, Source Intelligence, Evidence Vault con hash chain, orquestador IA multi-agente, RAG híbrido, gobierno de datos, informes PDF/DOCX/STIX, interoperabilidad TAXII/MISP/CASE, benchmarks de 100k/1M/10M.

## 3. Inventario de componentes

| Componente | Ruta | Estado real | Evidencia |
| :--- | :--- | :--- | :--- |
| API FastAPI | `apps/backend/app/api/**` | Operativo; 38 `operationId` | `python scripts/audit_sdd.py` 15/15 |
| Seguridad JWT/Argon2id | `app/core/security.py`, `users.py`, `apikeys.py` | Operativo | `tests/security/test_jwt.py`, `test_argon2.py` |
| RBAC | `app/core/rbac.py` | Operativo; 32 operaciones protegidas | `tests/security/test_rbac_matrix.py` |
| Auditoría | `app/core/audit.py` | Operativo; 1 evento/petición | `tests/security/test_audit_log.py` |
| Métricas | `app/core/metrics.py` | Operativo; `/metrics` interno | `tests/security/test_metrics.py` |
| Repositorio Neo4j | `app/db/repository.py` | Operativo (backend por defecto) | `tests/test_repository_contract.py` |
| Repositorio PostgreSQL v3.1 | `app/db/postgres_v31_repository.py` | Implementado; no es el backend por defecto | `tests/v3/test_v31_services.py` |
| Migración v3.1 | `migrations/v3.1/0001_schema.sql` | Contrato byte a byte; requiere PostgreSQL real | `tests/v3/db/*` (24 skipped sin Docker) |
| Ingesta NLP | `app/services/nlp_extractor.py`, `chunking.py`, `preflight.py` | Operativo | `tests/ingestion/*` |
| Coherencia | `app/services/coherence_engine.py` | Operativo | `tests/ingestion/test_coherence_engine.py` |
| GraphRAG | `app/services/graphrag_engine.py` | Textual/full-text; no híbrido vectorial+BM25 | `tests/ingestion/test_graphrag.py` |
| Entity Resolution | `app/services/entity_resolver*.py` | Implementado; sin señales explicables v3.2 | `tests/test_entity_resolution.py` |
| Correlación v3.1 | `app/services/correlation.py` | Operativo vía gateway | `tests/v3/test_v31_services.py` |
| Evidencia v3.1 | `app/services/evidence_service.py` | Inspector + verificación básica; sin hash chain | `tests/security/test_v31_api.py` |
| HERMES | `apps/agents/hermes/**` | Harness aislado con allowlist/OPSEC | 10 tests |
| Informante IA | `apps/informant-agent/**` | Operativo M2M | 36 tests |
| Frontend | `apps/frontend/**` | 7 superficies; 76 tests; sin E2E ejecutado | `npm test` 76 passed |
| Contratos | `contracts/**` | v3.1.0 provisional sellado | `contracts/SEAL.md` |
| CI | `.github/workflows/ci.yml`, `v3-db.yml` | 6 jobs; 2 gaps de dependencias | ver `CI_RECOVERY_REPORT.md` |
| Despliegue | `deploy/**` | Compose completo, DBs sin puertos | `deploy/docker-compose.prod.yml` |

## 4. Madurez por dominio

| Dominio | Madurez | Brecha principal |
| :--- | :--- | :--- |
| Autenticación/RBAC | Alta | Falta prueba de autorización en cada nueva ruta v3.2 |
| Custodia de evidencia | Media | Falta hash chain + manifiestos + checkpoints |
| Datos | Media | Dual-write/cutover pendientes; RLS probada solo manualmente |
| Orquestación de misión | Baja | No existe máquina de estados/scheduler/DLQ |
| Adquisición | Media | HERMES + Informante; faltan ARACNE/ARGOS |
| Fusión | Baja | Sin Almirantazgo por aserción ni motor de contradicciones |
| Entity Resolution | Media | Sin explicabilidad de señales ni abstención formal |
| SIGINT | Baja | Solo colocalización v3.1; no registro de sensores |
| IA | Media | Extracción LLM; sin orquestador multi-agente/guardrails |
| RAG | Media | GraphRAG textual; sin BM25+pgvector+reranking |
| Gobierno | Baja | Sin lattice TLP formal, retención ni pseudonimización con clave |
| Informes | Baja | Dossier básico; sin motor reproducible |
| Interoperabilidad | Baja | Sin STIX/TAXII/MISP/CASE |
| Frontend | Media | 7 superficies; faltan 9 vistas y E2E |

## 5. Limitaciones de esta auditoría

- **Docker no disponible** en el host: los 24 tests de `tests/v3/db` se omiten; no se declaran superados.
- **Node no estaba en el PATH** del host: la suite frontend se ejecutó en una copia con Node 22 descargado; los resultados se registran, pero el `node_modules` no se versiona.
- **No hay despliegue productivo**: no se probó Nginx/TLS real, backup/restore ni carga.
- **No se ejecutó DAST** ni escaneo de imágenes (requiere Docker/red).

## 6. Conclusión

La base es reutilizable y sólida. La estrategia correcta **no es reescribir**: es una capa aditiva v3.2 sobre los servicios existentes, con contratos y tests, manteniendo Neo4j como backend por defecto hasta demostrar paridad y rollback de PostgreSQL. Esta auditoría autoriza a continuar con tareas **no destructivas**; cualquier cutover, cambio de retención/permisos o despliegue queda bloqueado hasta aprobación humana.
