# Security Policy — OSINT NEXUS

## 1. Alcance

Backend FastAPI, frontend Next.js, agentes, contratos, migraciones, despliegue,
Evidence Vault y pipelines CI/CD.

## 2. Versiones soportadas

| Versión | Soporte |
| :--- | :--- |
| 3.2.x | Desarrollo activo; sello provisional |
| 3.1.x | Compatibilidad; sin nuevas funciones |
| < 3.1 | No soportada |

## 3. Reporte de vulnerabilidades

No abras un issue público con detalles explotables. Envía un informe privado al
responsable de seguridad con: descripción, impacto, pasos de reproducción, PoC,
versión/commit y mitigación propuesta. Acuse de recibo objetivo: 72 h.

## 4. Controles obligatorios

- Autenticación JWT corta + refresh; Argon2id para contraseñas/API Keys.
- RBAC por operación, TLP por dato y RLS en PostgreSQL.
- Validación Pydantic/JSON Schema en toda frontera.
- SQL parametrizado; sin shell con input; sin `eval`/`innerHTML` con datos.
- Rate limiting en login y mutaciones; límites de subida.
- Secretos fuera del repositorio; `.env` ignorado; gitleaks en CI.
- Dependencias auditadas (`pip-audit`, `npm audit`); CVEs HIGH/CRITICAL bloquean.
- Evidencia con SHA-256 + hash chain + manifiestos HMAC.
- Prompt injection: documento no confiable, allowlist de herramientas, cuarentena.
- Cabeceras: CSP, HSTS, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`.
- DB/Redis/Neo4j sin puertos publicados; egress controlado.

## 5. Prácticas prohibidas

- Interceptación de comunicaciones, descifrado, captura clandestina o seguimiento
  no autorizado.
- Suplantación de identidad o contacto engañoso automatizado.
- Hash simple de PII como sustituto de cifrado/HMAC.
- Silenciar CVEs, borrar tests o convertir errores en warnings para pasar CI.
- Desplegar con hallazgos CRITICAL/HIGH abiertos sin mitigación aprobada.

## 6. Respuesta a incidentes

1. Contener (aislar host/servicio, revocar claves/sensores).
2. Preservar evidencia y logs (no borrar).
3. Evaluar impacto TLP/PII y obligaciones legales.
4. Erradicar y recuperar desde backup verificado.
5. Postmortem sin culpables, con acciones y pruebas de regresión.

## 7. Auditoría

`python scripts/audit_sdd.py`, `bash scripts/validate-contracts.sh`,
`pip-audit`, gitleaks, `pytest`, Vitest/Playwright. Un test omitido se documenta
como `SKIPPED`/`NOT_EXECUTED`, nunca como `PASS`.
