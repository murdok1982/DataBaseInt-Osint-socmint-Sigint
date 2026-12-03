# IMPLEMENTATION MATRIX — OSINT NEXUS 3.2

> Fecha: 2026-12-03 · Estado real, no aspiracional.
> Leyenda: **HECHO** (código + tests) · **PARCIAL** · **BLOQUEADO** (decisión
> humana) · **NO EXISTE**.

## 1. Núcleo de inteligencia

| Capacidad | Estado | Evidencia / límite |
| :--- | :--- | :--- |
| Auth JWT + refresh + Argon2id | HECHO | `tests/security/test_jwt.py`, `test_argon2.py` |
| RBAC por operación (56 ops) | HECHO | `tests/security/test_rbac_matrix.py`, `audit_sdd.py` |
| Auditoría de accesos | HECHO | `tests/security/test_audit_log.py` |
| Métricas Prometheus | HECHO | `tests/security/test_metrics.py` |
| Grafo Neo4j operativo | HECHO | `tests/test_repository_contract.py` |
| PostgreSQL v3.1 (DDL/repos) | PARCIAL | 24 tests requieren Docker |
| Dual-write/cutover | BLOQUEADO | `SPEC-GAP-001`; requiere aprobación |
| RLS con usuarios reales | PARCIAL | Verificado manualmente; CI pendiente |

## 2. Evidencia y custodia

| Capacidad | Estado | Evidencia |
| :--- | :--- | :--- |
| SHA-256 + hash chain | HECHO | `tests/v32/test_evidence_vault.py` |
| Ledger append-only JSONL | HECHO | `JsonlVaultStore` + fsync |
| Manifiestos HMAC | HECHO | `manifest.py` + tests |
| Checkpoints/truncamiento | HECHO | `CheckpointRegistry` + tests |
| WORM físico / KMS | NO EXISTE | Riesgo residual documentado |

## 3. DIRECTOR_CELL

| Capacidad | Estado | Evidencia |
| :--- | :--- | :--- |
| Estados de misión | HECHO | `test_mission_orchestrator.py` |
| Scheduler/idempotencia | HECHO | `scheduler.py` + tests |
| Reintentos/backoff/DLQ | HECHO | `test_scheduler_retries_then_dead_letters` |
| Circuit breaker | HECHO | `test_circuit_breaker_opens_and_recovers` |
| Persistencia distribuida | PARCIAL | En memoria; adaptador Redis/Celery pendiente |

## 4. Adquisición y fuentes

| Capacidad | Estado | Evidencia |
| :--- | :--- | :--- |
| HERMES harness | HECHO | `apps/agents/hermes` (10 tests) |
| Informante IA M2M | HECHO | 36 tests |
| ARACNE | NO EXISTE | Solo especificado |
| ARGOS | NO EXISTE | Solo especificado |
| Source Intelligence | HECHO | `test_source_intelligence.py` |
| Adaptadores OSINT externos | NO EXISTE | Requiere allowlist/SSRF |

## 5. ATENEA / fusión

| Capacidad | Estado | Evidencia |
| :--- | :--- | :--- |
| Almirantazgo `[A-F][1-6]` | HECHO | `test_admiralty.py` |
| Correlación multi-INT | HECHO | `test_multiint_correlation.py` |
| Entity Resolution v4 | HECHO | `test_entity_resolution_v4.py` |
| Contradicciones | HECHO | fusión/ER/informes |
| Aplicación al grafo validado | PARCIAL | Endpoint v3.1 de propuestas; worker `apply` pendiente |

## 6. SIGINT

| Capacidad | Estado | Evidencia |
| :--- | :--- | :--- |
| Registro/autorización de sensores | HECHO | `test_sigint.py` |
| Normalización/enmascarado | HECHO | `test_sigint.py` |
| Policy engine TLP/misión | HECHO | `policy.py` + tests |
| Correlación sintética | HECHO | `synthetic.py` + tests |
| Interceptación/descifrado | NO EXISTE (prohibido) | Diseño |

## 7. IA y RAG

| Capacidad | Estado | Evidencia |
| :--- | :--- | :--- |
| Proveedor local/offline | HECHO | `EchoProvider` |
| Ollama/OpenAI-compatible | HECHO (cliente) | No probado contra servidor real |
| 12 perfiles y allowlist | HECHO | `test_ai_orchestrator.py` |
| Prompt injection | HECHO | `test_ai_orchestrator.py` |
| Presupuesto/rate limit | HECHO | `test_ai_orchestrator.py` |
| BM25+vector+grafo | HECHO | `test_rag.py` |
| Citas/abstención | HECHO | `test_rag.py` |
| Evaluación | HECHO | `services/ai/evaluation.py` |

## 8. Gobierno, informes e interoperabilidad

| Capacidad | Estado | Evidencia |
| :--- | :--- | :--- |
| TLP lattice | HECHO | `test_governance.py` |
| Propósito/base jurídica | HECHO | `purpose.py` + tests |
| Retención con aprobación | HECHO | `retention.py` + tests |
| Pseudonimización HMAC | HECHO | `test_governance.py` |
| Informe reproducible | HECHO | `test_reporting.py` |
| STIX 2.1 | HECHO | `test_interop.py` |
| ATT&CK/GeoJSON | HECHO | `test_interop.py` |
| TAXII/MISP/CASE | NO EXISTE | Progresivo |

## 9. Frontend

| Vista | Estado | Evidencia |
| :--- | :--- | :--- |
| Shell + navegación responsive | HECHO | build Next |
| Panel táctico (grafo/dossier/análisis/coherencia) | HECHO | 76 tests previos |
| Misiones | HECHO | `MissionsView` |
| Fuentes | HECHO | `SourcesView` |
| Evidence Vault | HECHO | `EvidenceVaultView` |
| Correlación | HECHO | `CorrelationView` |
| GraphRAG | HECHO | `GraphRagView` + test |
| Informes | HECHO | `ReportsView` |
| GEOINT | HECHO (incertidumbre) | `GeointView` |
| Hipótesis | HECHO | `HypothesesView` |
| Temporal | HECHO | `TemporalView` |
| Agentes | HECHO | `AgentsView` |
| Auditoría | HECHO | `AuditView` |
| Salud | HECHO | `HealthView` |
| E2E/axe | PARCIAL | CI; no ejecutado en host |

## 10. Operación

| Capacidad | Estado |
| :--- | :--- |
| Compose/TLS/redes | HECHO (config) |
| Backup/restore | HECHO (scripts) / restore no probado |
| DAST/Trivy/carga | NO EXISTE |
| Runbooks | HECHO (`docs/OPERATIONS_RUNBOOK.md`) |
| Despliegue productivo | BLOQUEADO | Aprobación humana |
