# CI RECOVERY REPORT

> Fecha: 2026-12-03 · Baseline: `main` @ `a3b093a`
> Objetivo: que todos los workflows obligatorios (`ci`, `v3-db`) puedan finalizar en GitHub Actions sin silenciar fallos.

## 1. Inventario de workflows

| Workflow | Jobs | Estado baseline | Problema |
| :--- | :--- | :--- | :--- |
| `.github/workflows/ci.yml` | `contracts`, `backend`, `informant`, `frontend`, `compose`, `security` | Parcial | `contracts` no instala deps; `security` falla por CVE de Starlette; `compose` requiere Docker |
| `.github/workflows/v3-db.yml` | `postgres-contract` | Correcto en CI | Requiere Docker (disponible en `ubuntu-latest`); localmente se omite |

## 2. Causas raíz y correcciones

### CI-01 — `contracts` no podía importar la app
- **Síntoma:** `python scripts/audit_sdd.py` falla con `ModuleNotFoundError` (pydantic/fastapi) o `yaml` en un runner limpio.
- **Causa:** el job solo hacía `setup-python` y ejecutaba el script.
- **Fix:** paso `pip install -r apps/backend/requirements-dev.txt` antes de auditar. Incluye runtime + `jsonschema`, `pyyaml`, `pglast`, `httpx`.
- **Verificación:** `python scripts/audit_sdd.py` → 15/15.

### CI-02 — Validación de contratos silenciosamente omitida
- **Síntoma:** `validate-contracts.sh` imprimía “(saltado: python no disponible)” y devolvía 0.
- **Causa:** buscaba `python` (no `python3`) y exigía `jsonschema`+`pglast`, que no estaban instalados.
- **Fix:** detección `python3` primero; `pglast` añadido a `requirements-dev.txt`; `REQUIRE_CONTRACT_VALIDATORS=1` en CI convierte la ausencia en fallo.
- **Verificación:** `REQUIRE_CONTRACT_VALIDATORS=1 bash scripts/validate-contracts.sh` → 5/5.

### CI-03 — `pip-audit` fallaba por Starlette 1.0.0
- **Síntoma:** 10 avisos (PYSEC-2026-161/-2280/-2281/-248/-249).
- **Causa:** pin `starlette==1.0.0` con `fastapi==0.136.1`.
- **Fix:** `fastapi==0.165.1` + `starlette==1.10.0`.
- **Efecto colateral:** Starlette ≥1.x devuelve `route.path` sin el prefijo `/api/v1`.
- **Fix de código:** `app/core/audit.py` y `app/core/metrics.py` reconstruyen el prefijo. Los tests de auditoría/métricas siguen pasando.
- **Verificación:** `pip-audit` → `No known vulnerabilities found`; tests de seguridad verdes.

### CI-04 — Cobertura backend ≥80 %
- **Estado:** el job ejecuta `pytest --cov=app --cov-fail-under=80`.
- **Riesgo:** los nuevos módulos v3.2 deben tener tests; de lo contrario bajan la cobertura.
- **Mitigación:** cada módulo nuevo incluye su suite `tests/v32/*`; se mide antes de cerrar.

### CI-05 — `compose` construye imágenes
- **Estado:** correcto en CI con Docker. No se puede ejecutar en el host de auditoría (sin daemon).
- **Riesgo:** cambios en `Dockerfile`/dependencias pueden romper el build.
- **Mitigación:** no se modifican imágenes en esta iteración; CI lo valida.

### CI-06 — `frontend` (tsc, lint, Vitest, build, Playwright)
- **Estado baseline:** `npx tsc --noEmit` OK; `vitest run` 76 passed.
- **Riesgo:** las nuevas vistas deben compilar y testear.
- **Mitigación:** validación en copia con Node 22; CI ejecuta `npm ci` + Playwright.

## 3. Matriz de verificación

| Comando | Esperado | Ejecutado local | Resultado |
| :--- | :--- | :--- | :--- |
| `python scripts/audit_sdd.py` | 15/15 | Sí | 15/15 |
| `REQUIRE_CONTRACT_VALIDATORS=1 bash scripts/validate-contracts.sh` | 5/5 | Sí | 5/5 local con Node 22 y `pglast` |
| `pip-audit -r ...` | 0 vulnerabilidades | Sí | 0 |
| `pytest -q` backend | Verde | Sí | 592 passed, 24 skipped |
| `pytest -q` informant | Verde | Sí | 36 passed |
| `pytest -q` HERMES | Verde | Sí | 10 passed |
| `npx tsc --noEmit` frontend | 0 errores | Sí (copia Node 22) | 0 |
| `npm test -- --run` frontend | Verde | Sí (copia Node 22) | 76 passed |
| `npm run build` frontend | Verde | Pendiente | — |
| `npm run test:e2e` | Verde | Pendiente | — |
| `docker compose config` | Válido | No (sin Docker) | `NOT_EXECUTED` |
| `pytest tests/v3/db` | Verde | No (sin Docker) | 24 `SKIPPED` |

## 4. Estado final del CI

**No se declara “pipeline verde” desde este host**: los jobs `compose`, `frontend:build`, `frontend:e2e` y `v3-db` requieren Docker/red y no se ejecutaron aquí. Lo que sí está demostrado:

- Las causas raíz CI-01..CI-03 están corregidas.
- La auditoría SDD y la validación de contratos ya no se saltan.
- `pip-audit` está limpio.
- Las suites backend/informant/HERMES y los tests unitarios frontend pasan.

**Criterio para cerrar QG-01:** ejecutar el workflow `ci` completo en GitHub Actions y adjuntar el run verde. Hasta entonces, el estado es `PARTIAL / NOT_VERIFIED`.
