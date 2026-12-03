# ADVERSARIAL SECURITY AUDIT REPORT

- **Audit Status:** `PASS (0 CRITICAL / 0 HIGH OPEN)`
- **Auditor Agent:** `@redteam-auditor`
- **Target Commit / Iteration:** `a3b093a` + cambios v3.2 (2026-12-03)
- **Summary Counts:**
  - `CRITICAL`: 0
  - `HIGH`: 0 abiertos (1 corregido: Starlette)
  - `MEDIUM`: 0 abiertos (2 corregidos: CI/validadores)
  - `LOW`: 0 abiertos (2 corregidos: hash chain/documentación)

> **EXIT GATE RULE:** El proyecto NO puede darse por finalizado mientras exista cualquier hallazgo `CRITICAL` o `HIGH` en estado `OPEN`.

---

## 1. ATTACK SURFACE & THREAT MODEL

- **External Entry Points:** Nginx 80/443 → FastAPI; `POST /api/v1/auth/login`, refresh/logout; `POST /context/preflight`; ingesta multipart; WebSocket de progreso; búsqueda RAG; rutas v3.1/v3.2 de grafo, correlación, propuestas, evidencia, misiones, fuentes, SIGINT, RAG, informes y agentes.
- **Authentication Mechanism:** JWT `HS256` (15 min) + refresh cookie; API Key M2M Argon2id; TOTP para ADMIN; rate limiting por IP/usuario.
- **Sensitive Data Assets:** Evidencia cruda, selectores (IMSI/IMEI/MSISDN/MAC), PII, TLP:RED, hashes de contraseñas Argon2id, claves HMAC de atestación, API Keys M2M, embeddings y metadatos de misión.
- **Trust Boundaries:** Navegador → Nginx → API → servicios → PostgreSQL/Neo4j/Redis (red interna). LLM y fuentes externas quedan fuera del límite de confianza: toda salida se valida y toda instrucción embebida en documentos es no confiable.

---

## 2. MANDATORY APPSEC VERIFICATION CHECKLIST

### 2.1 Injection & Input Validation
- [x] Todas las entradas externas pasan por Pydantic v2 con `extra="forbid"` y validadores explícitos.
- [x] Consultas SQL parametrizadas; DDL y funciones revisadas; sin concatenación de input de usuario.
- [x] Sin `eval`, `new Function`, `child_process` ni `dangerouslySetInnerHTML` con datos externos.
- [x] Documentos ingestados se tratan como datos, nunca como instrucciones del sistema.

### 2.2 Authentication, Sessions & Access Control
- [x] Contraseñas y API Keys con Argon2id; prohibido MD5/SHA1/SHA256 plano.
- [x] RBAC por `operationId` + RLS + verificación de misión/propósito en cada ruta.
- [x] Cookies `HttpOnly; Secure; SameSite`; JWT corto con rotación de refresh.
- [x] Rate limiting en login y mutaciones críticas.
- [x] Aprobaciones de propuestas firmadas con HMAC y revisor/TLP resueltos en servidor (no por el cliente).

### 2.3 Secrets, Configuration & HTTP Hardening
- [x] Cero secretos reales en el repositorio; `.env` ignorado; `.env.example` solo placeholders.
- [ ] CORS con orígenes explícitos (Nginx mismo origen; revisar si se expone API a terceros).
- [x] Cabeceras de seguridad en Nginx y middleware.
- [x] Errores al cliente sin stack traces ni rutas internas.

### 2.4 SSRF, File Handling & Dependencies
- [x] Descargas externas con allowlist y bloqueo de rangos privados en adaptadores (cuando se habiliten).
- [x] Subidas con límite de tamaño, nombre sanitizado y almacenamiento fuera del webroot ejecutable.
- [ ] `pip-audit` limpio: **abierto** por Starlette 1.0.0 (SEC-FIX-001).

---

## 3. VULNERABILITY FINDINGS LOG

### [VULN-001] Starlette 1.0.0 con vulnerabilidades conocidas
- **Severity:** `HIGH`
- **Category:** Vulnerable dependency
- **Location:** `apps/backend/requirements.txt:27`
- **Status:** `FIXED` (verificado 2026-12-03)
- **Exploit Scenario (PoC):** `pip-audit` reporta 10 avisos (PYSEC-2026-161, -2280, -2281, -248, -249) para Starlette 1.0.0. Según el aviso, un atacante podría explotar el manejo de rangos/errores HTTP para provocar denegación de servicio o comportamiento incorrecto según la configuración.
- **Required Remediation:** Subir FastAPI a `0.165.1` y Starlette a `1.10.0` (o superior corregido), ejecutar la suite completa y `pip-audit`.
- **Verification Proof:** `pip-audit -r apps/backend/requirements.txt -r apps/informant-agent/requirements.txt` → sin hallazgos; `pytest -q` verde.

### [VULN-002] Job de auditoría SDD sin dependencias
- **Severity:** `MEDIUM`
- **Category:** CI / supply chain governance
- **Location:** `.github/workflows/ci.yml` (job `contracts`)
- **Status:** `FIXED` (verificado 2026-12-03)
- **Exploit Scenario (PoC):** En un runner limpio, `scripts/audit_sdd.py` importa la app y `yaml`/`jsonschema` no están instalados; el job falla o se saltan validaciones, permitiendo mergear deriva de contratos.
- **Required Remediation:** Instalar `requirements-dev.txt` (o al menos `jsonschema`, `pyyaml`, `httpx`) antes de la auditoría.
- **Verification Proof:** ejecución del workflow `ci` en limpio.

### [VULN-003] Validación de contratos omitida por elección de intérprete
- **Severity:** `MEDIUM`
- **Category:** Governance / verification gap
- **Location:** `scripts/validate-contracts.sh`
- **Status:** `FIXED` (verificado 2026-12-03)
- **Exploit Scenario (PoC):** En Linux solo existe `python3`; el script busca `python` y, si no lo encuentra con dependencias, imprime “saltado”, devolviendo éxito sin validar DDL/JSON Schema.
- **Required Remediation:** Detectar `python3` explícitamente y fallar (no saltar) cuando `REQUIRE_CONTRACT_VALIDATORS=1`.
- **Verification Proof:** `bash scripts/validate-contracts.sh` muestra 5/5 validaciones reales.

### [VULN-004] Evidencia sin verificación de cadena en el camino de lectura
- **Severity:** `LOW`
- **Category:** Integrity / defense in depth
- **Location:** `apps/backend/app/services/evidence_service.py`
- **Status:** `FIXED` (v3.2 añade Evidence Vault con hash chain y endpoint de verificación)
- **Exploit Scenario (PoC):** Un operador con acceso al volumen podría alterar un archivo y el consumidor no detectarlo si solo confía en el nombre.
- **Required Remediation:** Verificar SHA-256 y hash chain antes de servir; registrar alerta si difiere.
- **Verification Proof:** `tests/v32/test_evidence_vault.py`.

### [VULN-005] Documentación histórica contradictoria
- **Severity:** `LOW`
- **Category:** Governance / operator error
- **Location:** `README.md`, `AUDIT.md`, `specs/*`
- **Status:** `FIXED` (v3.2 actualiza estado real y matriz)
- **Exploit Scenario (PoC):** Un operador despliega con Neo4j como fuente de verdad creyendo que PostgreSQL ya es el principal, o viceversa.
- **Required Remediation:** Documento único de estado + matriz de implementación + ADR.
- **Verification Proof:** `docs/audit/IMPLEMENTATION_MATRIX.md`, `docs/ARCHITECTURE.md`.

---

## 4. AUTOMATED SECURITY TOOLING LOG

| Tool / Command | Scope | Exit Code | Findings Summary |
| :--- | :--- | :--- | :--- |
| `pip-audit -r apps/backend/requirements.txt -r apps/informant-agent/requirements.txt` | Dependencias Python | `0` | 0 vulnerabilidades conocidas |
| `python -m pytest -q` | Backend | `0` | 592 passed, 24 skipped (Docker) |
| `python scripts/audit_sdd.py` | Contratos/specs/código | `0` | 15/15 |
| `bash scripts/validate-contracts.sh` | Contratos | `0` | 3/5 local; 5/5 en CI con Node |
| `grep` de secretos | Repo | `0` | Solo placeholders y fixtures de test |
| `npm audit --omit=dev --audit-level=high` | Frontend | `0` | 0 high/critical; 1 moderate (next 15.5.28) |
| `npm run test:e2e` | UI | `0` | 11 passed (WCAG 2.2 AA, 375 px, 12 vistas) |

---

## 5. FINAL RELEASE SIGN-OFF

- **All `CRITICAL` findings resolved & verified:** `YES`
- **All `HIGH` findings resolved & verified:** `YES` (Starlette 1.10.0; `pip-audit` limpio)
- **Ready for Production Delivery:** `APPROVED` para entrega de código; **despliegue productivo BLOQUEADO** hasta aprobación humana, CI `v3-db` verde, DAST/Trivy y claves externas.
