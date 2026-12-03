# TECHNICAL DEBT — Registro priorizado

> Baseline: `main` @ `a3b093a` · Fecha: 2026-12-03
> Escala: **P0** bloquea release/seguridad · **P1** bloquea un gate de fase · **P2** mejora planificada.

## 1. Deuda P0 (seguridad / corrección)

| ID | Deuda | Impacto | Evidencia | Plan |
| :--- | :--- | :--- | :--- | :--- |
| TD-01 | Starlette 1.0.0 con 10 avisos de vulnerabilidad | Cadena de suministro / DoS | `pip-audit` 2026-12-03 | Subir a FastAPI 0.165.1 + Starlette 1.10.0; suite completa |
| TD-02 | Job `contracts` no instala dependencias de auditoría | El gate SDD falla o se salta | `.github/workflows/ci.yml` | Instalar `requirements-dev.txt` antes de auditar |
| TD-03 | `validate-contracts.sh` omite validación DDL/JSON Schema si no hay `python` con `pglast` | Contrato podría divergir sin detección | ejecución local 2026-12-03 | Añadir `pglast` a dev; detectar `python3`; modo estricto en CI |
| TD-04 | Evidence Vault sin hash chain verificable en lectura | Integridad probatoria | `app/services/evidence_service.py` | Implementar cadena + manifiestos + checkpoints (TASK-005..007) |

## 2. Deuda P1 (gates de fase)

| ID | Deuda | Impacto | Plan |
| :--- | :--- | :--- | :--- |
| TD-05 | Dual-write PostgreSQL/Neo4j no implementado | Migración v3.1 no es operativa | TASK-042..044 de `specs/TASKS.md`; no destructivo |
| TD-06 | RLS probada manualmente, no en CI con Testcontainers | Gate QG-02/QG-04 abierto | CI `v3-db.yml` ya existe; requiere runner con Docker |
| TD-07 | No hay orquestador de misión (estados, DLQ, circuit breaker) | DIRECTOR_CELL incompleto | Implementación v3.2 `services/missions` |
| TD-08 | No hay motor de fuentes (independencia/republicación) | Sobrestimación de corroboración | Implementación v3.2 `services/sources` |
| TD-09 | No hay Almirantazgo por aserción ni motor de contradicciones | Calidad analítica | Implementación v3.2 `services/fusion` |
| TD-10 | Entity Resolution sin explicabilidad ni abstención | Riesgo de fusión indebida | Implementación v3.2 `services/entity_resolution` |
| TD-11 | No hay registro/autorización de sensores SIGINT | Riesgo de uso no autorizado | Implementación v3.2 `services/sigint` |
| TD-12 | No hay orquestador IA con allowlist/guardrails | Prompt injection/exfiltración | Implementación v3.2 `services/ai` |
| TD-13 | RAG no es híbrido y no verifica citas | Alucinación | Implementación v3.2 `services/rag` |
| TD-14 | Sin gobierno formal de TLP/propósito/retención | Fuga de clasificación | Implementación v3.2 `services/governance` |
| TD-15 | Informes no reproducibles ni exportables a STIX | Difusión limitada | Implementación v3.2 `services/reporting` + `interop` |
| TD-16 | Faltan 9 vistas del Command Center | Operación incompleta | Implementación v3.2 frontend |
| TD-17 | E2E Playwright no ejecutado y accesibilidad no certificada | Gate QG-09 | Ejecutar en CI; no declarar VERIFIED sin evidencia |

## 3. Deuda P2 (calidad / mantenibilidad)

| ID | Deuda | Impacto | Plan |
| :--- | :--- | :--- | :--- |
| TD-18 | Documentación histórica contradice el estado actual (`AUDIT.md` v2.2, `SPEC.md` v3.0, TASKS v3.1) | Error operativo | `docs/audit/SDD_CONSISTENCY.md` + README actualizado |
| TD-19 | `docs/adr/` solo contiene ADR-002 | Decisiones no trazables | Añadir ADR-001/003..007 en `docs/ARCHITECTURE.md` |
| TD-20 | Tests de frontend no cubren las nuevas vistas | Regresión visual | Vitest + Playwright |
| TD-21 | Sin benchmarks reproducibles 100k/1M/10M | Capacidad desconocida | Script de benchmark; documentar límites del hardware |
| TD-22 | `pytest` emite ~12k warnings (deprecaciones Python 3.14) | Ruido operativo | Fijar Python 3.12 en CI; evaluar filtros |
| TD-23 | Sin SAST/DAST/container scanning en CI | Cobertura de seguridad parcial | Añadir Bandit/Semgrep/Trivy en fase posterior |
| TD-24 | `mypy` declarado pero no ejecutado en CI | Tipado no verificado | Añadir job de tipado estricto por módulo |

## 4. Deuda eliminada en esta iteración

| ID | Deuda | Evidencia de cierre |
| :--- | :--- | :--- |
| TD-01 | Starlette CVE | `pip-audit` → “No known vulnerabilities found” |
| TD-02 | Dependencias del job de contratos | `.github/workflows/ci.yml` + `validate-contracts.sh` estricto |
| TD-03 | Validadores omitidos | `pglast` en `requirements-dev.txt`; `REQUIRE_CONTRACT_VALIDATORS=1` |
| TD-04 | Hash chain de evidencia | `apps/backend/app/services/evidence_vault/**` + tests v3.2 |
| TD-07..TD-16 | Servicios y vistas v3.2 | Ver `IMPLEMENTATION_MATRIX.md` y `TASKS.md` |

## 5. Regla de no degradación

Ninguna deuda se cierra eliminando tests, convirtiendo errores en warnings o silenciando vulnerabilidades. Un test omitido por falta de Docker/Node se registra como `SKIPPED`/`NOT_EXECUTED`, nunca como `PASS`.
