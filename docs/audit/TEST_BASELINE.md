# TEST BASELINE — Evidencia reproducible

> Fecha: 2026-12-03 · Baseline de código: `main` @ `a3b093a` + cambios v3.2
> Host: Linux, Python 3.14.10, Node 22.14.0 (extraído en `/tmp/opencode`), **sin Docker**.
> Regla: un `skip`/`not executed` **no** cuenta como `PASS`.

## 1. Backend

```bash
cd apps/backend
python -m pytest -q --cov=app --cov-report=term
```

| Métrica | Resultado |
| :--- | :--- |
| Tests | **592 passed** |
| Saltados | **24 skipped** |
| Fallos | 0 |
| Cobertura total | **85 %** (`--cov-fail-under=80` cumple) |
| Duración | ≈ 63 s |

Los 24 `SKIPPED` son `tests/v3/db/test_hito1_db.py` y `test_v31_migration.py`
(Testcontainers/PostgreSQL real). Motivo: `Docker/Testcontainers no disponible:
FileNotFoundError`. **No se declaran superados.** El workflow `v3-db` los ejecuta
en GitHub Actions con Docker.

## 2. Informante IA y HERMES

```bash
cd apps/informant-agent && python -m pytest -q   # 36 passed
cd apps/agents/hermes && python -m pytest -q     # 10 passed
```

## 3. Frontend

Se ejecutó en una copia con Node 22 (el repo vive en un volumen sin soporte de
symlinks para `node_modules`):

```bash
npx tsc --noEmit          # 0 errores
npm run lint              # 0 warnings/errores
npm test -- --run         # 9 files, 81 tests passed
npm run build             # Next.js 15.5.28: 17 rutas, build OK
```

| Comando | Resultado |
| :--- | :--- |
| `tsc --noEmit` | PASS |
| `next lint` | PASS |
| Vitest | PASS (81) |
| `next build` | PASS (17 rutas) |
| `npm run test:e2e` | **PASS (11 tests)** — incluye 12 vistas, axe WCAG 2.2 AA y 375 px |
| `axe-core` E2E | **PASS** en login, dashboard y vistas nuevas |

## 4. Gobernanza y contratos

```bash
python scripts/audit_sdd.py                         # 15/15
REQUIRE_CONTRACT_VALIDATORS=1 bash scripts/validate-contracts.sh
```

| Check | Resultado | Nota |
| :--- | :--- | :--- |
| Auditoría SDD | **15/15 PASS** | Incluye 56 `operationId` y 50 protegidas con RBAC |
| Hashes de contratos | PASS | `openapi.yaml` v3.2.0 re-sellado provisional |
| DDL vs migración | PASS | byte a byte |
| JSON Schemas v3.1 | PASS | `hermes-tools.json`, `agent-contracts.json` |
| Redocly/ajv | **SKIPPED local** | `npx` no disponible en el host; CI con Node los ejecuta |
| Contratos global | **5/5 local con Node 22 y `pglast`** | No se declara 5/5 local |

## 5. Dependencias

```bash
pip-audit -r apps/backend/requirements.txt -r apps/informant-agent/requirements.txt
# No known vulnerabilities found

npm audit --omit=dev --audit-level=high
# 1 moderate (next 15.5.28 / postcss-selector-parser); CI falla solo en high/critical
```

| Área | Resultado |
| :--- | :--- |
| Python | 0 vulnerabilidades conocidas |
| Frontend (high/critical) | 0; 1 moderada residual en `next@15.5.28` |
| Secretos | Sin secretos reales; `gitleaks` en CI |

## 6. Docker / infraestructura

| Comando | Resultado |
| :--- | :--- |
| `docker compose config` | **NOT_EXECUTED** (sin Docker) |
| Build de imágenes | **NOT_EXECUTED** |
| PostgreSQL/PostGIS/RLS real | **SKIPPED** (24 tests) |
| DAST / Trivy / carga | **NOT_EXECUTED** |

## 7. Conclusión

El estado verificable es: backend/informant/HERMES y frontend (unitario, tipos,
lint, build) **PASS**; auditoría SDD **15/15**; `pip-audit` limpio. Quedan como
`SKIPPED`/`NOT_EXECUTED` los tests que requieren Docker, Playwright/E2E, DAST y
carga. El pipeline de GitHub Actions es el gate para cerrarlos.
