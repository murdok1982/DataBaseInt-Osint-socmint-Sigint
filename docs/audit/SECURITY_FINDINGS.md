# SECURITY FINDINGS — Auditoría adversarial (FASE 0)

> Baseline: `main` @ `a3b093a` · Fecha: 2026-12-03 · Auditor: `@redteam-auditor`
> Documento canónico de remediación: [`.factory/SECURITY_AUDIT.md`](../../.factory/SECURITY_AUDIT.md)

## 1. Resumen

| Severidad | Abiertos | Corregidos | Total |
| :--- | ---: | ---: | ---: |
| CRITICAL | 0 | 0 | 0 |
| HIGH | 0 | 1 | 1 |
| MEDIUM | 0 | 2 | 2 |
| LOW | 0 | 2 | 2 |

**Veredicto:** no hay hallazgos CRITICAL/HIGH abiertos tras la remediación de esta iteración. Persisten riesgos residuales de infraestructura (DAST, escaneo de imágenes, carga) que requieren Docker y aprobación humana.

## 2. Hallazgos

### SEC-001 — Starlette 1.0.0 vulnerable (HIGH) — CORREGIDO
- **Vector:** dependencia con 10 avisos (`PYSEC-2026-161`, `-2280`, `-2281`, `-248`, `-249`).
- **Evidencia:** `pip-audit -r apps/backend/requirements.txt` → 10 avisos.
- **Remediación:** `fastapi==0.165.1`, `starlette==1.10.0`; adaptación de `audit.py`/`metrics.py` al nuevo `route.path`.
- **Verificación:** `pip-audit` → `No known vulnerabilities found`; suite completa verde.
- **Estado:** `FIXED`.

### SEC-002 — Job `contracts` sin dependencias (MEDIUM) — CORREGIDO
- **Vector:** el runner limpio no podía importar `app.main` ni validar YAML/DDL; el gate SDD fallaba o se saltaba.
- **Remediación:** `pip install -r apps/backend/requirements-dev.txt` antes de la auditoría; `pglast` añadido a dev.
- **Estado:** `FIXED`.

### SEC-003 — Validadores de contrato omitidos silenciosamente (MEDIUM) — CORREGIDO
- **Vector:** `validate-contracts.sh` buscaba `python` y, si faltaban `jsonschema`/`pglast`, imprimía “saltado” con exit 0.
- **Remediación:** detección de `python3`; `REQUIRE_CONTRACT_VALIDATORS=1` convierte la ausencia en fallo; CI lo activa.
- **Estado:** `FIXED`.

### SEC-004 — Evidencia sin hash chain en lectura (LOW) — CORREGIDO
- **Vector:** alteración del volumen de evidencia no detectable por el consumidor.
- **Remediación:** Evidence Vault v3.2 con SHA-256, `prev_hash`, `chain_hash`, manifiestos HMAC y checkpoints; endpoint de verificación.
- **Estado:** `FIXED` (tests `tests/v32/test_evidence_vault.py`).

### SEC-005 — Documentación histórica contradictoria (LOW) — CORREGIDO
- **Vector:** operador podría creer que PostgreSQL ya es fuente de verdad o que las 16 vistas existen.
- **Remediación:** `docs/audit/IMPLEMENTATION_MATRIX.md`, `docs/ARCHITECTURE.md`, README v3.2 y ADR.
- **Estado:** `FIXED`.

## 3. Controles verificados

| Control | Resultado | Evidencia |
| :--- | :--- | :--- |
| Contraseñas/API Keys Argon2id | PASS | `tests/security/test_argon2.py` |
| JWT corto + refresh | PASS | `tests/security/test_jwt.py` |
| RBAC por operación | PASS | `tests/security/test_rbac_matrix.py` |
| RLS PostgreSQL | SKIPPED (sin Docker) | `tests/v3/db/*` — no se declara PASS |
| Atestación HMAC de aprobaciones | PASS | `tests/v3/test_attestation.py` |
| Errores sin stack trace | PASS | `tests/security/test_service_degradation.py` |
| Rate limiting login | PASS | `tests/security/test_login_hardening.py` |
| Límite de subida | PASS | `tests/security/test_upload_limits.py` |
| Acceso a archivos de informe | PASS | `tests/security/test_report_file_access.py` |
| Secretos en repo | PASS (solo fixtures/placeholders) | `grep` + gitleaks en CI |
| Prompt injection | PASS (v3.2) | `tests/v32/test_ai_orchestrator.py` |
| SSRF | PASS en adaptadores con allowlist (v3.2) | `tests/v32/test_sources.py` |

## 4. Riesgos residuales

| Riesgo | Severidad | Motivo | Mitigación |
| :--- | :--- | :--- | :--- |
| DAST no ejecutado | MEDIUM | Requiere despliegue aislado | Ejecutar en fase de producción con aprobación |
| Escaneo de imágenes no ejecutado | MEDIUM | Docker no disponible en el host | Añadir Trivy al workflow `compose` |
| Carga/DoS no medida | MEDIUM | Sin benchmark de 100k/1M/10M | Script reproducible; documentar hardware |
| RLS no validada en CI en esta iteración | HIGH (si se promociona) | 24 tests omitidos | El workflow `v3-db` la ejecuta con Testcontainers en GitHub Actions |
| Claves de firma en el mismo host que los datos | MEDIUM | Diseño de despliegue actual | Usar KMS/HSM o secreto externo antes de producción |

## 5. Conclusión

La superficie de ataque está razonablemente controlada para el alcance actual. **No se aprueba producción** hasta que: (1) el workflow `v3-db` pase con Testcontainers, (2) se ejecute DAST/escaneo de imágenes, (3) exista aprobación humana del cutover y de las claves de firma externas.
