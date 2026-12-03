# Threat Model (STRIDE) — OSINT NEXUS v3.2

## 1. Activos

- Evidencia original y metadatos de adquisición.
- Selectores sensibles (IMSI, IMEI, MSISDN, MAC, coordenadas).
- Grafos validados, hipótesis y contradicciones.
- Credenciales JWT/API Keys, claves HMAC de atestación/manifiestos.
- Misiones, PIR/EEI, base jurídica y finalidad.
- Registros de auditoría y manifiestos.

## 2. Fronteras de confianza

```text
Navegador no confiable → Nginx → API (autenticada) → servicios → DB interna
Fuentes/documentos no confiables → sanitización → LLM local → validación estricta
Proveedores externos opcionales → egress gateway → sin secretos ni PII
```

## 3. Amenazas y mitigaciones

| ID | STRIDE | Amenaza | Mitigación | Estado |
| :--- | :--- | :--- | :--- | :--- |
| T-01 | Spoofing | Robo de JWT/API Key | JWT 15 min, refresh HttpOnly, Argon2id, rotación, rate limit | Implementado |
| T-02 | Tampering | Alteración de evidencia | SHA-256 + hash chain + manifiesto HMAC + checkpoint | Implementado |
| T-03 | Repudiation | Operador niega una decisión | Auditoría con actor/request_id; atestación HMAC de aprobaciones | Implementado |
| T-04 | Information disclosure | Fuga TLP:RED a VIEWER | RBAC + clearance + RLS + filtros RAG | Implementado; RLS pendiente de CI Docker |
| T-05 | DoS | Ingesta masiva / login brute force | Límites de tamaño, rate limit, timeouts, backpressure | Parcial |
| T-06 | Elevation | IDOR / propuesta aplicada sin aprobación | RBAC por operación + revisión + `fn_decide_proposal` firmada | Implementado |
| T-07 | Injection | SQLi/NoSQLi/command | SQL parametrizado, Pydantic estricto, sin shell con input | Implementado |
| T-08 | XSS | Documento malicioso en UI | React escapa por defecto; sin `dangerouslySetInnerHTML` | Implementado |
| T-09 | SSRF | URL de fuente maliciosa | Allowlist de adaptadores, bloqueo de rangos privados | Parcial (adaptadores futuros) |
| T-10 | Prompt injection | Documento intenta cambiar instrucciones | Delimitadores + detección + cuarentena + sin herramientas | Implementado |
| T-11 | Supply chain | Dependencia vulnerable | `pip-audit`, `npm audit`, gitleaks, imágenes fijadas | Implementado; añadir Trivy |
| T-12 | Model poisoning | Salida inventada | Groundedness, citas verificadas, abstención | Implementado |
| T-13 | Sensor abuse | Telemetría no autorizada | Registro de sensores, misión/finalidad, revocación, policy engine | Implementado |
| T-14 | Key compromise | Robo de clave de firma | Clave fuera del vault; KMS/HSM pendiente | Parcial |
| T-15 | Privacy | Tratamiento sin base jurídica | PurposeContext obligatorio, retención y revisión | Implementado |

## 4. Riesgos residuales

- DAST, escaneo de imágenes y pruebas de carga no ejecutados en este host.
- RLS/PostGIS no validados localmente por ausencia de Docker; CI `v3-db` debe
  ejecutarlos.
- Claves de firma en variables de entorno; migrar a KMS/HSM antes de producción.
- Persistencia de servicios v3.2 en proceso; no hay durabilidad ni HA demostrada.
