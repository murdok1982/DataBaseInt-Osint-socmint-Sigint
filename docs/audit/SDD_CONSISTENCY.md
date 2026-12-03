# SDD CONSISTENCY — Auditoría de trazabilidad

> Baseline: `main` @ `a3b093a` · Fecha: 2026-12-03
> Objetivo: detectar contradicciones entre specs, contratos, código, tests y documentación.

## 1. Cadena de trazabilidad observada

```text
SPEC.md v3.0.0 (aprobada 2026-10-23)
  └─ specs/SPEC-01..04 v3.1 + SPEC-GAP-001
       └─ contracts/openapi.yaml v3.1.0 (sello PROVISIONAL)
       └─ contracts/v3/hermes-tools.json v3.1.0
       └─ contracts/v3/db-contract-v3.1.sql v3.1.0
            └─ migrations/v3.1/0001_schema.sql (byte a byte igual)
       └─ apps/backend/app/** (38 operationId implementados)
       └─ apps/backend/tests/** (472 passed, 24 skipped)
       └─ specs/TASKS.md (TASK-01..48; parcialmente ejecutado)
```

## 2. Checks automáticos

| Check | Resultado | Evidencia |
| :--- | :--- | :--- |
| Hashes de contratos == `SEAL.md` | PASS (6/6) | `scripts/audit_sdd.py` |
| Migración v3.1 == contrato DDL | PASS | `audit_sdd.py` `HASH:v3.1-sync` |
| `operationId` contrato → código | PASS (38/38) | `audit_sdd.py` |
| Código sin operaciones huérfanas | PASS | `audit_sdd.py` |
| Labels/relaciones grafo ⊆ SPEC-01 | PASS (11/16) | `audit_sdd.py` |
| Extracción ⊆ SPEC-01 | PASS | `audit_sdd.py` |
| RBAC cubre operaciones protegidas | PASS (32/32) | `audit_sdd.py` |
| Specs con Criterios de Aceptación | PASS | `audit_sdd.py` |

## 3. Contradicciones detectadas y resolución

| ID | Contradicción | Evidencia | Resolución |
| :--- | :--- | :--- | :--- |
| SDD-01 | `README.md` anuncia “478 tests”; la suite real da 472 passed + 24 skipped | `pytest -q` 2026-12-03 | Actualizar README con cifras reales y separar PASS/SKIPPED |
| SDD-02 | `SPEC.md` v3.0 dice “Neo4j por defecto”; `specs/TASKS.md` v3.1 dice PostgreSQL objetivo | `config.py` `DEFAULT_GRAPH_BACKEND="neo4j"` | Documentar estado real: Neo4j operativo, PostgreSQL objetivo; ADR-001/006 |
| SDD-03 | `AUDIT.md` describe baseline v2.2 (`e90ac34`), no v3.1 | `AUDIT.md` cabecera | Mantener como histórico; nueva auditoría en `docs/audit/` |
| SDD-04 | `TASKS.md` declara UI “hecho parcial” con 76 tests; no hay rutas `/missions`, `/events/:id` | `apps/frontend/src/app/` solo `/` y `/login` | Implementar vistas v3.2; no declarar VERIFIED las que falten |
| SDD-05 | `contracts/SEAL.md` v3.1 es PROVISIONAL pero README lo muestra como badge sin matiz | README + SEAL | Badge “provisional”; nueva entrada de sello v3.2 provisional |
| SDD-06 | `AGENTS.md` del proyecto describe v3.0 y zonas v3; no menciona v3.2 | `AGENTS.md` | Añadir sección v3.2 con zonas y reglas de las nuevas tareas |
| SDD-07 | `docs/` solo tiene `MANUAL_TECNICO.md` y ADR-002; faltan los 10 documentos obligatorios | `find docs` | Crear `ARCHITECTURE`, `DATA_MODEL`, `AGENT_ARCHITECTURE`, `EVIDENCE_CHAIN`, `DEPLOYMENT`, `DISASTER_RECOVERY`, `THREAT_MODEL`, `OPERATIONS_RUNBOOK`, `SECURITY`, `PRIVACY` |
| SDD-08 | `requirements-dev.txt` declara `mypy` pero CI no lo ejecuta | `.github/workflows/ci.yml` | Registrar como TD-24; no declarar tipado verificado |
| SDD-09 | `validate-contracts.sh` dice “5/5” en SEAL pero en local ejecutaba 3/5 | ejecución 2026-12-03 | Corregir script y re-ejecutar con `pglast` |
| SDD-10 | `SPEC-GAP-001` (dual-write) sigue abierto | `specs/SPEC-GAP-001-dual-write.md` | No cerrar; mantener bloqueado cutover |

## 4. Estado de sellado

- **v3.1.0:** provisional. No se promociona porque los tests de Testcontainers/PostGIS no se han ejecutado en este host y falta `EXPLAIN` de consultas nuevas.
- **v3.2.0:** se sella **provisionalmente** con los endpoints aditivos de esta iteración. Requiere:
  1. Revisión humana de la spec v3.2 y del contrato.
  2. Workflow `v3-db` verde con Docker.
  3. Suite completa backend/frontend.
  4. Aprobación explícita para producción.

## 5. Regla de resolución

Si código, contrato y spec se contradicen, **gana la spec aprobada**; el código se corrige o se abre una nueva spec y se re-sella. Nunca se edita un contrato sellado en silencio. Esta iteración sigue esa regla: los cambios v3.2 son aditivos, están documentados y el sello se marca como provisional.
