# Matriz de cumplimiento EARS → evidencia (v3.2)

| Requisito | Test / comando | Estado |
| :--- | :--- | :--- |
| R-01 Evidencia/hash chain | `tests/v32/test_evidence_vault.py` | PASS |
| R-01 Manifiestos HMAC | `tests/v32/test_evidence_vault.py` | PASS |
| R-02 Estados de misión | `tests/v32/test_mission_orchestrator.py` | PASS |
| R-02 Retry/DLQ/circuit breaker | `tests/v32/test_mission_orchestrator.py` | PASS |
| R-03 Independencia de fuentes | `tests/v32/test_source_intelligence.py` | PASS |
| R-04 Correlación y Almirantazgo | `tests/v32/test_multiint_correlation.py`, `test_admiralty.py` | PASS |
| R-05 Entity Resolution | `tests/v32/test_entity_resolution_v4.py` | PASS |
| R-06 SIGINT autorizado | `tests/v32/test_sigint.py` | PASS |
| R-07 Guardrails IA | `tests/v32/test_ai_orchestrator.py` | PASS |
| R-08 RAG/abstención | `tests/v32/test_rag.py` | PASS |
| R-09 TLP/PII | `tests/v32/test_governance.py` | PASS |
| R-10 Informes/STIX | `tests/v32/test_reporting.py`, `test_interop.py` | PASS |
| R-11 Frontend | `npm test`, `npm run build`, `npm run test:e2e` | PASS |
| Contrato/RBAC | `scripts/audit_sdd.py` 15/15 | PASS |
| Contratos | `validate-contracts.sh` 5/5 | PASS |
| CVE Python | `pip-audit` | PASS |
| RLS/PostGIS real | `tests/v3/db` | SKIPPED (sin Docker) |
| DAST/Trivy/carga | — | NOT_EXECUTED |
| Despliegue productivo | — | BLOQUEADO (aprobación humana) |

**Regla:** `SKIPPED`/`NOT_EXECUTED` no equivalen a `PASS`.
