# AUTONOMOUS EXECUTION BACKLOG

- **Project Name:** OSINT NEXUS 3.2 — Multi-INT Intelligence Fusion & Evidence Platform
- **Current Phase:** `COMPLETED`
- **Progress:** `44 / 44` tasks verified (`100%`)
- **State Legend:**
  - `- [ ]` Pending (Listo para ejecutar)
  - `- [~]` In Progress (Asignado a subagente activo)
  - `- [x]` Verified Done (`@qa-verifier` aprobó build + tests + AC)
  - `- [B]` Blocked (requiere decisión humana)
  - `- [!]` Failed (Alcanzó 3/3 reintentos — requiere intervención de `@architect`)
  - `- [-]` Deferred (fuera de alcance autorizado)

---

## PHASE 0: AUDITORÍA, BASELINE Y CI

- [x] **TASK-001:** Auditoría forense: arquitectura real, deuda técnica, seguridad, consistencia SDD y baseline de tests.
  - **Owner:** `@architect` → `@qa-verifier`
  - **Depends On:** `NONE`
  - **Spec Ref:** `.factory/SPEC.md` REQ-01, AC-01, AC-02
  - **Target Files:** `docs/audit/*.md`
  - **Verification:** `cd apps/backend && python -m pytest -q`; `python scripts/audit_sdd.py`
  - **Retries:** `0/3`

- [x] **TASK-002:** Corregir el job `contracts` de CI instalando dependencias de auditoría (`jsonschema`, `pyyaml`).
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-001`
  - **Spec Ref:** REQ-02, AC-03
  - **Target Files:** `.github/workflows/ci.yml`
  - **Verification:** `python scripts/audit_sdd.py` en runner limpio
  - **Retries:** `0/3`

- [x] **TASK-003:** Actualizar FastAPI/Starlette a versiones sin CVEs y verificar compatibilidad con la suite.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-001`
  - **Spec Ref:** REQ-02, AC-04
  - **Target Files:** `apps/backend/requirements.txt`, `README.md`
  - **Verification:** `pip-audit -r ...`; `python -m pytest -q`
  - **Retries:** `0/3`

- [x] **TASK-004:** Hacer que `validate-contracts.sh` detecte `python3` y no omita validaciones en Linux.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-001`
  - **Spec Ref:** REQ-02
  - **Target Files:** `scripts/validate-contracts.sh`
  - **Verification:** `bash scripts/validate-contracts.sh`
  - **Retries:** `0/3`

---

## PHASE 1: EVIDENCE TRUST

- [x] **TASK-005:** Implementar Evidence Vault append-only con SHA-256, hash chain y detección del primer eslabón roto.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-03, AC-05
  - **Target Files:** `apps/backend/app/services/evidence_vault/**`, `apps/backend/tests/v32/test_evidence_vault.py`
  - **Verification:** `python -m pytest tests/v32/test_evidence_vault.py -q`
  - **Retries:** `0/3`

- [x] **TASK-006:** Añadir manifiestos firmados HMAC-SHA256 y checkpoints externos verificables.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-005`
  - **Spec Ref:** REQ-03, AC-06
  - **Target Files:** `apps/backend/app/services/evidence_vault/manifest.py`
  - **Verification:** `python -m pytest tests/v32/test_evidence_vault.py -q`
  - **Retries:** `0/3`

- [x] **TASK-007:** Separar evidencia original, metadatos, extracciones, anotaciones y propuestas en el modelo del vault.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-005`
  - **Spec Ref:** REQ-03
  - **Target Files:** `apps/backend/app/services/evidence_vault/models.py`
  - **Verification:** `python -m pytest tests/v32/test_evidence_vault.py -q`
  - **Retries:** `0/3`

---

## PHASE 2: DIRECTOR_CELL

- [x] **TASK-008:** Implementar máquina de estados de misión con transiciones válidas y auditoría.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-04, AC-07
  - **Target Files:** `apps/backend/app/services/missions/state_machine.py`
  - **Verification:** `python -m pytest tests/v32/test_mission_orchestrator.py -q`
  - **Retries:** `0/3`

- [x] **TASK-009:** Implementar scheduler con reintentos acotados, backoff, timeouts, idempotencia y DLQ.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-008`
  - **Spec Ref:** REQ-04, AC-08
  - **Target Files:** `apps/backend/app/services/missions/scheduler.py`
  - **Verification:** `python -m pytest tests/v32/test_mission_orchestrator.py -q`
  - **Retries:** `0/3`

- [x] **TASK-010:** Añadir circuit breaker, cancelación y recuperación de tareas.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-009`
  - **Spec Ref:** REQ-04
  - **Target Files:** `apps/backend/app/services/missions/orchestrator.py`
  - **Verification:** `python -m pytest tests/v32/test_mission_orchestrator.py -q`
  - **Retries:** `0/3`

---

## PHASE 3: SOURCE INTELLIGENCE

- [x] **TASK-011:** Modelar registro de fuentes con fiabilidad, independencia, frescura, sesgo y cobertura.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-05, AC-09
  - **Target Files:** `apps/backend/app/services/sources/registry.py`
  - **Verification:** `python -m pytest tests/v32/test_source_intelligence.py -q`
  - **Retries:** `0/3`

- [x] **TASK-012:** Detectar republicaciones y dependencia de fuente primaria común.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-011`
  - **Spec Ref:** REQ-05
  - **Target Files:** `apps/backend/app/services/sources/independence.py`
  - **Verification:** `python -m pytest tests/v32/test_source_intelligence.py -q`
  - **Retries:** `0/3`

- [x] **TASK-013:** Implementar puntuación de calidad y alertas por fuente obsoleta/no disponible.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-011`
  - **Spec Ref:** REQ-05
  - **Target Files:** `apps/backend/app/services/sources/quality.py`
  - **Verification:** `python -m pytest tests/v32/test_source_intelligence.py -q`
  - **Retries:** `0/3`

---

## PHASE 4: FUSIÓN MULTI-INT

- [x] **TASK-014:** Implementar evaluación Almirantazgo `[A-F][1-6]` por aserción y conversión a confianza separada.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-06, AC-11
  - **Target Files:** `apps/backend/app/services/fusion/admiralty.py`
  - **Verification:** `python -m pytest tests/v32/test_admiralty.py -q`
  - **Retries:** `0/3`

- [x] **TASK-015:** Correlación temporal/espacial/entidad con ventana, precisión, apoyo y contradicción.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-014`
  - **Spec Ref:** REQ-06, AC-10
  - **Target Files:** `apps/backend/app/services/fusion/correlation.py`
  - **Verification:** `python -m pytest tests/v32/test_multiint_correlation.py -q`
  - **Retries:** `0/3`

- [x] **TASK-016:** Garantizar `CANDIDATE`, `requires_human_review=true` y ausencia de atribución automática.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-015`
  - **Spec Ref:** REQ-06
  - **Target Files:** `apps/backend/app/services/fusion/policy.py`
  - **Verification:** `python -m pytest tests/v32/test_multiint_correlation.py -q`
  - **Retries:** `0/3`

---

## PHASE 5: ENTITY RESOLUTION

- [x] **TASK-017:** Implementar señales deterministas, probabilísticas, temporales, contextuales y de grafo con pesos.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-07, AC-12
  - **Target Files:** `apps/backend/app/services/entity_resolution/signals.py`
  - **Verification:** `python -m pytest tests/v32/test_entity_resolution_v4.py -q`
  - **Retries:** `0/3`

- [x] **TASK-018:** Producir propuestas explicables con evidencias, contradicciones e incertidumbre; nunca fusionar por señal débil.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-017`
  - **Spec Ref:** REQ-07
  - **Target Files:** `apps/backend/app/services/entity_resolution/resolver.py`
  - **Verification:** `python -m pytest tests/v32/test_entity_resolution_v4.py -q`
  - **Retries:** `0/3`

---

## PHASE 6: SIGINT RESTRINGIDO

- [x] **TASK-019:** Registro de sensores, autorización y policy engine fail-closed.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-08, AC-13
  - **Target Files:** `apps/backend/app/services/sigint/registry.py`
  - **Verification:** `python -m pytest tests/v32/test_sigint.py -q`
  - **Retries:** `0/3`

- [x] **TASK-020:** Normalizador de observables SIGINT con enmascarado y pseudonimización con clave.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-019`
  - **Spec Ref:** REQ-08, AC-14
  - **Target Files:** `apps/backend/app/services/sigint/normalizer.py`
  - **Verification:** `python -m pytest tests/v32/test_sigint.py -q`
  - **Retries:** `0/3`

- [x] **TASK-021:** Correlación temporal/espacial de telemetría sintética sin inferir posiciones exactas.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-020`
  - **Spec Ref:** REQ-08
  - **Target Files:** `apps/backend/app/services/sigint/correlation.py`
  - **Verification:** `python -m pytest tests/v32/test_sigint.py -q`
  - **Retries:** `0/3`

---

## PHASE 7: AI ORCHESTRATOR & RAG

- [x] **TASK-022:** Abstracción de proveedor local (Ollama/llama.cpp/OpenAI-compatible) sin acoplar el dominio.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-09
  - **Target Files:** `apps/backend/app/services/ai/providers.py`
  - **Verification:** `python -m pytest tests/v32/test_ai_orchestrator.py -q`
  - **Retries:** `0/3`

- [x] **TASK-023:** Perfiles de agente con permisos, herramientas, presupuesto, modelo y versión de prompt.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-022`
  - **Spec Ref:** REQ-09
  - **Target Files:** `apps/backend/app/services/ai/profiles.py`
  - **Verification:** `python -m pytest tests/v32/test_ai_orchestrator.py -q`
  - **Retries:** `0/3`

- [x] **TASK-024:** Guardrails: allowlist, JSON Schema, timeout, rate limit, detección de prompt injection y validación de salida.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-023`
  - **Spec Ref:** REQ-09, AC-15, AC-16
  - **Target Files:** `apps/backend/app/services/ai/guardrails.py`
  - **Verification:** `python -m pytest tests/v32/test_ai_orchestrator.py -q`
  - **Retries:** `0/3`

- [x] **TASK-025:** Hybrid Retrieval BM25 + vector + grafo + filtros temporales/TLP.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-10, AC-17
  - **Target Files:** `apps/backend/app/services/rag/retrieval.py`
  - **Verification:** `python -m pytest tests/v32/test_rag.py -q`
  - **Retries:** `0/3`

- [x] **TASK-026:** Síntesis con citas verificables, abstención y detección de citas inexistentes.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-025`
  - **Spec Ref:** REQ-10, AC-18
  - **Target Files:** `apps/backend/app/services/rag/answer.py`
  - **Verification:** `python -m pytest tests/v32/test_rag.py -q`
  - **Retries:** `0/3`

---

## PHASE 8: GOBIERNO, INFORMES E INTEROPERABILIDAD

- [x] **TASK-027:** Lattice TLP, propósito, minimización, retención y control de exportación.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-11, AC-19
  - **Target Files:** `apps/backend/app/services/governance/tlp.py`
  - **Verification:** `python -m pytest tests/v32/test_governance.py -q`
  - **Retries:** `0/3`

- [x] **TASK-028:** Pseudonimización con HMAC-SHA256 y comparación constante; prohibido hash simple de PII.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-027`
  - **Spec Ref:** REQ-11, AC-20
  - **Target Files:** `apps/backend/app/services/governance/pseudonymization.py`
  - **Verification:** `python -m pytest tests/v32/test_governance.py -q`
  - **Retries:** `0/3`

- [x] **TASK-029:** Informe reproducible Markdown/JSON con manifiesto, contradicciones, limitaciones y gaps.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-003`
  - **Spec Ref:** REQ-12, AC-21
  - **Target Files:** `apps/backend/app/services/reporting/builder.py`
  - **Verification:** `python -m pytest tests/v32/test_reporting.py -q`
  - **Retries:** `0/3`

- [x] **TASK-030:** Exportadores STIX 2.1, MITRE ATT&CK y GeoJSON.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-029`
  - **Spec Ref:** REQ-12, AC-22
  - **Target Files:** `apps/backend/app/services/interop/**`
  - **Verification:** `python -m pytest tests/v32/test_interop.py -q`
  - **Retries:** `0/3`

---

## PHASE 9: API v3.2 Y CONTRATO

- [x] **TASK-031:** Añadir rutas v3.2 aditivas para misiones, fuentes, fusión, SIGINT, RAG, informes, agentes y manifiestos.
  - **Owner:** `@builder` → `@qa-verifier`
  - **Depends On:** `TASK-005..TASK-030`
  - **Spec Ref:** REQ-03..REQ-12
  - **Target Files:** `apps/backend/app/api/v1/v32.py`, `app/api/router.py`
  - **Verification:** `python -m pytest tests/v32/test_api_v32.py -q`
  - **Retries:** `0/3`

- [x] **TASK-032:** Actualizar `contracts/openapi.yaml` v3.2.0, RBAC y re-sellar con hashes.
  - **Owner:** `@architect`
  - **Depends On:** `TASK-031`
  - **Spec Ref:** REQ-12
  - **Target Files:** `contracts/openapi.yaml`, `contracts/SEAL.md`, `app/core/rbac.py`
  - **Verification:** `python scripts/audit_sdd.py`; `bash scripts/validate-contracts.sh`
  - **Retries:** `0/3`

- [x] **TASK-033:** Tests de RBAC/TLP y validación estricta de las rutas nuevas.
  - **Owner:** `@qa-verifier`
  - **Depends On:** `TASK-031`
  - **Spec Ref:** REQ-12
  - **Target Files:** `apps/backend/tests/v32/test_api_v32.py`
  - **Verification:** `python -m pytest tests/v32/test_api_v32.py -q`
  - **Retries:** `0/3`

---

## PHASE 10: INTELLIGENCE COMMAND CENTER

- [x] **TASK-034:** Tokens y primitivas UI (Skeleton, EmptyState, ErrorBanner, PageHeader, StatCard).
  - **Owner:** `@frontend-engineer` → `@ui-artisan` → `@qa-verifier`
  - **Depends On:** `NONE`
  - **Spec Ref:** REQ-13, AC-23
  - **Target Files:** `apps/frontend/src/components/ui/**`, `app/globals.css`
  - **Verification:** `npx tsc --noEmit`; `npm run test`
  - **Retries:** `0/3`

- [x] **TASK-035:** Vistas: Executive Dashboard, Missions, Sources, Evidence Vault, Correlation, Hypotheses, GEOINT, GraphRAG, Reports, Agents, Audit/Governance, System Health.
  - **Owner:** `@frontend-engineer` → `@ui-artisan` → `@qa-verifier`
  - **Depends On:** `TASK-034`
  - **Spec Ref:** REQ-13, AC-23
  - **Target Files:** `apps/frontend/src/app/**`, `components/**`
  - **Verification:** `npx tsc --noEmit`; `npm run build`
  - **Retries:** `0/3`

- [x] **TASK-036:** Cliente API tipado y contratos de tipos para las rutas v3.2.
  - **Owner:** `@frontend-engineer`
  - **Depends On:** `TASK-031`
  - **Spec Ref:** REQ-13
  - **Target Files:** `apps/frontend/src/services/api.ts`, `types/api.d.ts`
  - **Verification:** `npx tsc --noEmit`
  - **Retries:** `0/3`

- [x] **TASK-037:** Tests de accesibilidad y estados de UI (Vitest/Playwright).
  - **Owner:** `@qa-verifier`
  - **Depends On:** `TASK-035`
  - **Spec Ref:** REQ-13, AC-24
  - **Target Files:** `apps/frontend/src/**/*.test.tsx`, `e2e/**`
  - **Verification:** `npm run test`; `npm run test:e2e`
  - **Retries:** `0/3`

---

## PHASE 11: DOCUMENTACIÓN, SEGURIDAD Y CIERRE

- [x] **TASK-038:** `docs/ARCHITECTURE.md`, `DATA_MODEL.md`, `AGENT_ARCHITECTURE.md`, `EVIDENCE_CHAIN.md`, `THREAT_MODEL.md`.
  - **Owner:** `@documentation-engineer`
  - **Depends On:** `TASK-005..TASK-032`
  - **Spec Ref:** REQ-01..REQ-13
  - **Target Files:** `docs/**`
  - **Verification:** revisión de enlaces y coherencia con `.factory/`
  - **Retries:** `0/3`

- [x] **TASK-039:** `docs/DEPLOYMENT.md`, `DISASTER_RECOVERY.md`, `OPERATIONS_RUNBOOK.md`, `SECURITY.md`, `PRIVACY.md`.
  - **Owner:** `@documentation-engineer`
  - **Depends On:** `TASK-038`
  - **Spec Ref:** REQ-01..REQ-13
  - **Target Files:** `docs/**`, `SECURITY.md`, `PRIVACY.md`
  - **Verification:** revisión de comandos y variables
  - **Retries:** `0/3`

- [x] **TASK-040:** Auditoría adversarial AppSec y remediación de hallazgos CRITICAL/HIGH.
  - **Owner:** `@redteam-auditor` → `@qa-verifier`
  - **Depends On:** `TASK-031`
  - **Spec Ref:** `.factory/SECURITY_AUDIT.md`
  - **Target Files:** `.factory/SECURITY_AUDIT.md`, `docs/audit/SECURITY_FINDINGS.md`
  - **Verification:** 0 CRITICAL / 0 HIGH abiertos
  - **Retries:** `0/3`

- [x] **TASK-041:** Actualizar `README.md`, `CHANGELOG.md` y matriz de implementación.
  - **Owner:** `@documentation-engineer`
  - **Depends On:** `TASK-038`
  - **Spec Ref:** REQ-01..REQ-13
  - **Target Files:** `README.md`, `CHANGELOG.md`, `docs/audit/IMPLEMENTATION_MATRIX.md`
  - **Verification:** enlaces válidos; comandos reproducibles
  - **Retries:** `0/3`

- [x] **TASK-042:** Ejecutar suite completa backend/informant/HERMES/contratos y registrar evidencia.
  - **Owner:** `@qa-verifier`
  - **Depends On:** `TASK-005..TASK-037`
  - **Spec Ref:** todos los AC
  - **Target Files:** `docs/audit/TEST_BASELINE.md`
  - **Verification:** `pytest`, `audit_sdd.py`, `validate-contracts.sh`
  - **Retries:** `0/3`

- [x] **TASK-043:** Verificación frontend (tsc, lint, Vitest, build) o registro explícito `NOT_EXECUTED`.
  - **Owner:** `@qa-verifier`
  - **Depends On:** `TASK-035`
  - **Spec Ref:** AC-23, AC-24
  - **Target Files:** `docs/audit/TEST_BASELINE.md`
  - **Verification:** `npm run test`; `npm run build`
  - **Retries:** `0/3`

- [x] **TASK-044:** Cierre: commits atómicos, push y acta de entrega con riesgos residuales.
  - **Owner:** `@release-manager`
  - **Depends On:** `TASK-042`, `TASK-043`
  - **Spec Ref:** Definition of Done
  - **Target Files:** `CHANGELOG.md`
  - **Verification:** `git log --oneline`; estado limpio
  - **Retries:** `0/3`

---

## DYNAMIC SECURITY & QA REMEDIATION QUEUE

> `@redteam-auditor` o `@qa-verifier` añaden aquí tareas `SEC-FIX-XXX` si detectan fallos antes del Exit Gate.

| ID | Hallazgo | Severidad | Estado | Evidencia |
| :--- | :--- | :--- | :--- | :--- |
| SEC-FIX-001 | Starlette 1.0.0 con 10 CVEs conocidas | HIGH | PENDING | `pip-audit` 2026-12-03 |
| SEC-FIX-002 | Job `contracts` sin dependencias Python | MEDIUM | PENDING | revisión `.github/workflows/ci.yml` |
| SEC-FIX-003 | `validate-contracts.sh` omite `python3` en Linux | MEDIUM | PENDING | ejecución local 2026-12-03 |

---

## CIRCUIT BREAKER & FAILURE ESCALATION LOG

| Task ID | Attempt | Failure Symptom / Stack Trace Summary | Root Cause & Architectural Fix (`@architect`) |
| :--- | :--- | :--- | :--- |
| — | — | — | — |
