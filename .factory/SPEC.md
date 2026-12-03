# PROJECT SPECIFICATION (SINGLE SOURCE OF TRUTH)

- **Project Name:** OSINT NEXUS 3.2 — Multi-INT Intelligence Fusion & Evidence Platform
- **Status:** `IN_PROGRESS`
- **Target Stack:** Python 3.12+ (FastAPI 0.165.x, Pydantic v2, psycopg 3, Neo4j 5) · PostgreSQL 16 + PostGIS + pgvector · Next.js 15 + TypeScript strict + Tailwind + Cytoscape + MapLibre GL · Docker Compose
- **Repository:** `murdok1982/DataBaseInt-Osint-socmint-Sigint`
- **Last Updated By:** `@architect` (Orquestador)
- **Baseline:** `main` @ `a3b093a` (v3.1.0 provisional)

---

## 1. SCOPE & BOUNDARIES

### 1.1 In-Scope (Entregables Obligatorios)

- Auditoría forense del estado real (arquitectura, deuda, seguridad, SDD, baseline de tests, CI).
- Corrección de la cadena CI: dependencias del job de auditoría, `pip-audit`, compatibilidad FastAPI/Starlette y validación de contratos.
- Evidence Vault verificable: SHA-256, hash chain, manifiestos, checkpoints, verificación de manipulación y cadena de custodia.
- Mission Orchestrator (`DIRECTOR_CELL`): máquina de estados, scheduler, reintentos, idempotencia, circuit breaker, timeouts, DLQ, cancelación y auditoría.
- Governanza de fuentes (`Source Intelligence`): fiabilidad histórica, independencia, republicación, frescura y contradicciones.
- Motor de fusión multi-INT: evaluación Almirantazgo por aserción, correlación temporal/espacial/entidad con explicación y revisión humana.
- Entity Resolution explicable: señales deterministas/probabilísticas/temporales/contextuales/grafo, pesos y abstención.
- Módulo SIGINT restringido: registro de sensores, autorización, normalización, correlación con datos sintéticos y policy engine. Sin interceptación ni seguimiento.
- Orquestador de IA local multi-agente: perfiles, allowlist de herramientas, guardrails, detección de prompt injection, presupuestos y validación de salidas.
- Hybrid RAG / GraphRAG: BM25 + vector + grafo + filtros temporales/permiso, reranking, verificación de citas y abstención.
- Gobierno de datos y privacidad: TLP, propósito, minimización, retención, hashing con clave, control de exportación y borrado seguro.
- Reporting Engine reproducible: Markdown/JSON/STIX 2.1 con manifiesto de fuentes y evidencias.
- Interoperabilidad: STIX 2.1, MITRE ATT&CK, GeoJSON y OpenAPI.
- Intelligence Command Center: nuevas vistas y componentes con estados loading/empty/error, responsive y WCAG AA.
- Documentación operativa y de gobierno completa.

### 1.2 Out-of-Scope (Exclusiones Explícitas)

- Interceptación de comunicaciones privadas, captura clandestina, descifrado o explotación de redes de telecomunicaciones.
- Suplantación de identidad, contacto engañoso o ingeniería social automatizada.
- Acceso a cuentas privadas o evasión de controles de acceso.
- Migración destructiva, borrado del grafo validado o cutover a PostgreSQL en producción sin aprobación humana.
- Despliegue productivo, cambios de retención/permisos o ampliación de recopilación de datos personales.
- Declarar `VERIFIED` un test omitido por falta de infraestructura (Docker/PostGIS/Testcontainers).

---

## 2. USER ROLES & ACCESS MATRIX

| Role | Description | Auth Required | Allowed Resources / Actions |
| :--- | :--- | :--- | :--- |
| `VIEWER` | Operador humano de solo lectura | Sí (JWT) | Grafo, informes, evidencia a nivel TLP:GREEN, búsqueda, misiones en lectura |
| `ANALYST` | Analista de inteligencia | Sí (JWT) | Todo lo anterior + ingesta, propuestas, correlación, misiones, informes, resolución de coherencia |
| `ADMIN` | Administrador de la plataforma | Sí (JWT + TOTP) | Control total, gobierno, auditoría, agentes, configuración y exportación TLP:RED |
| `AI_INFORMANT` | Principal M2M del informante IA | Sí (API Key) | Solo `POST /context/preflight` y `POST /ingest/informant` |
| `SYSTEM` | Procesos internos (orquestador, workers) | Identidad de servicio | Mission Orchestrator, Evidence Vault, AI orchestrator; sin acceso a secretos de usuario |

Jerarquía humana: `ADMIN ⊃ ANALYST ⊃ VIEWER`. `AI_INFORMANT` queda fuera de la jerarquía.

---

## 3. FUNCTIONAL REQUIREMENTS & ACCEPTANCE CRITERIA

> **Regla para `@qa-verifier`:** Ningún `AC-XX` puede marcarse `[x]` sin un test automatizado o comando de verificación ejecutado con éxito.

### Feature 1: Auditoría y baseline (FASE 0)
- **REQ-01:** El repositorio SHALL documentar su arquitectura real, deuda técnica, hallazgos de seguridad, consistencia SDD, baseline de tests y matriz de implementación.
  - [x] **AC-01:** **Dado** el commit baseline, **cuando** se ejecuta `python -m pytest -q`, **entonces** se registra el resultado exacto (passed/skipped/failed) en `docs/audit/TEST_BASELINE.md`.
    - *Verification Test:* `cd apps/backend && python -m pytest -q`
  - [x] **AC-02:** **Dado** el repositorio, **cuando** se ejecuta `python scripts/audit_sdd.py`, **entonces** devuelve 15/15 checks OK y queda registrado.
    - *Verification Test:* `python scripts/audit_sdd.py`

### Feature 2: CI recuperable
- **REQ-02:** El pipeline SHALL instalar las dependencias necesarias para la auditoría SDD y SHALL fallar ante vulnerabilidades conocidas.
  - [x] **AC-03:** **Dado** un runner limpio, **cuando** ejecuta el job `contracts`, **entonces** `jsonschema` y `pyyaml` están disponibles antes de `audit_sdd.py`.
    - *Verification Test:* `.github/workflows/ci.yml` (job `contracts`) + `bash scripts/validate-contracts.sh`
  - [x] **AC-04:** **Dado** `pip-audit`, **cuando** audita `requirements.txt`, **entonces** no hay vulnerabilidades conocidas sin corregir.
    - *Verification Test:* `pip-audit -r apps/backend/requirements.txt -r apps/informant-agent/requirements.txt`

### Feature 3: Evidence Vault
- **REQ-03:** Toda evidencia SHALL conservar bytes, SHA-256, procedencia, TLP y un eslabón de hash chain verificable; una alteración SHALL detectarse.
  - [x] **AC-05:** **Dado** un lote de evidencias, **cuando** se verifica la cadena, **entonces** devuelve `valid=True`; si se altera un byte, **entonces** devuelve el primer eslabón roto.
    - *Verification Test:* `apps/backend/tests/v32/test_evidence_vault.py`
  - [x] **AC-06:** **Dado** un manifiesto firmado, **cuando** se modifica su contenido, **entonces** la firma HMAC no verifica.
    - *Verification Test:* `apps/backend/tests/v32/test_evidence_vault.py`

### Feature 4: Mission Orchestrator
- **REQ-04:** Una misión SHALL seguir la máquina `DRAFT→APPROVED→ACTIVE→PAUSED→COMPLETED/CANCELLED→ARCHIVED`, con transiciones inválidas rechazadas y auditoría.
  - [x] **AC-07:** **Dado** una misión `DRAFT`, **cuando** se intenta `COMPLETED`, **entonces** se rechaza con `InvalidTransition`.
    - *Verification Test:* `apps/backend/tests/v32/test_mission_orchestrator.py`
  - [x] **AC-08:** **Dado** un fallo transitorio, **cuando** el scheduler reintenta, **entonces** respeta el máximo y envía a DLQ al agotarlo.
    - *Verification Test:* `apps/backend/tests/v32/test_mission_orchestrator.py`

### Feature 5: Source Intelligence
- **REQ-05:** Las fuentes SHALL evaluarse por fiabilidad, independencia, frescura, sesgo, cobertura y republicación; diez republicaciones no equivalen a diez confirmaciones.
  - [x] **AC-09:** **Dado** un conjunto con fuente primaria y cinco republicaciones, **cuando** se calcula independencia, **entonces** cuenta como una sola fuente independiente.
    - *Verification Test:* `apps/backend/tests/v32/test_source_intelligence.py`

### Feature 6: Fusión multi-INT y Almirantazgo
- **REQ-06:** Toda aserción SHALL llevar código Almirantazgo `[A-F][1-6]` y la fusión SHALL separar evidencia de apoyo y contradictoria, sin atribución automática.
  - [x] **AC-10:** **Dado** dos observaciones con ventana temporal y precisión espacial, **cuando** se correlacionan, **entonces** el resultado es `CANDIDATE` con explicación y `requires_human_review=true`.
    - *Verification Test:* `apps/backend/tests/v32/test_multiint_correlation.py`
  - [x] **AC-11:** **Dado** un código `Z9`, **cuando** se parsea, **entonces** se rechaza.
    - *Verification Test:* `apps/backend/tests/v32/test_admiralty.py`

### Feature 7: Entity Resolution explicable
- **REQ-07:** Ninguna coincidencia SHALL fusionar entidades automáticamente; toda propuesta SHALL incluir señales, pesos, evidencias, contradicciones e incertidumbre.
  - [x] **AC-12:** **Dado** dos entidades que comparten solo un alias, **cuando** se resuelven, **entonces** el resultado es `NEEDS_REVIEW` (no `MERGE`).
    - *Verification Test:* `apps/backend/tests/v32/test_entity_resolution_v4.py`

### Feature 8: SIGINT restringido
- **REQ-08:** El módulo SIGINT SHALL registrar sensores autorizados y SHALL rechazar telemetría sin autorización, finalidad o misión; SHALL funcionar con datos sintéticos.
  - [x] **AC-13:** **Dado** un sensor no autorizado, **cuando** se ingesta telemetría, **entonces** se rechaza con `SensorNotAuthorized`.
    - *Verification Test:* `apps/backend/tests/v32/test_sigint.py`
  - [x] **AC-14:** **Dado** un IMSI/MSISDN, **cuando** se serializa, **entonces** aparece enmascarado y con hash con clave.
    - *Verification Test:* `apps/backend/tests/v32/test_sigint.py`

### Feature 9: AI Orchestrator y guardrails
- **REQ-09:** El LLM SHALL ejecutarse tras una allowlist de herramientas, validación JSON Schema y detección de prompt injection; SHALL funcionar con proveedores locales.
  - [x] **AC-15:** **Dado** un documento con instrucciones maliciosas, **cuando** se procesa, **entonces** se marca `INJECTION_SUSPECTED` y no se ejecutan herramientas no autorizadas.
    - *Verification Test:* `apps/backend/tests/v32/test_ai_orchestrator.py`
  - [x] **AC-16:** **Dado** una salida que no cumple el esquema, **cuando** se valida, **entonces** se rechaza sin reintentar infinitamente.
    - *Verification Test:* `apps/backend/tests/v32/test_ai_orchestrator.py`

### Feature 10: Hybrid RAG / GraphRAG
- **REQ-10:** Toda respuesta factual SHALL citar evidencias verificables y SHALL abstenerse si no hay evidencia suficiente.
  - [x] **AC-17:** **Dado** una consulta sin evidencia, **cuando** se responde, **entonces** `abstained=true` y no se inventan fuentes.
    - *Verification Test:* `apps/backend/tests/v32/test_rag.py`
  - [x] **AC-18:** **Dado** una respuesta con cita inexistente, **cuando** se verifica, **entonces** se elimina la afirmación o se marca no verificada.
    - *Verification Test:* `apps/backend/tests/v32/test_rag.py`

### Feature 11: Gobierno de datos y privacidad
- **REQ-11:** La clasificación de un resultado SHALL ser al menos tan restrictiva como la de sus evidencias; los identificadores sensibles SHALL usar hashing con clave.
  - [x] **AC-19:** **Dado** evidencias TLP:AMBER y TLP:RED, **cuando** se fusionan, **entonces** el resultado es TLP:RED.
    - *Verification Test:* `apps/backend/tests/v32/test_governance.py`
  - [x] **AC-20:** **Dado** un teléfono, **cuando** se pseudonimiza, **entonces** el hash sin clave no coincide y el hash con clave sí.
    - *Verification Test:* `apps/backend/tests/v32/test_governance.py`

### Feature 12: Reporting e interoperabilidad
- **REQ-12:** Un informe SHALL ser reproducible e incluir manifiesto de fuentes, versiones y evidencias; STIX 2.1 SHALL exportar bundle válido.
  - [x] **AC-21:** **Dado** un análisis, **cuando** se genera el informe, **entonces** incluye secciones obligatorias y manifiesto con SHA-256.
    - *Verification Test:* `apps/backend/tests/v32/test_reporting.py`
  - [x] **AC-22:** **Dado** un grafo, **cuando** se exporta a STIX 2.1, **entonces** el bundle tiene `type=bundle` y objetos con `id` STIX.
    - *Verification Test:* `apps/backend/tests/v32/test_interop.py`

### Feature 13: Intelligence Command Center
- **REQ-13:** Las vistas SHALL implementar loading, empty y error, ser responsive (375/768/1440) y accesibles (WCAG AA).
  - [x] **AC-23:** **Dado** una vista sin datos, **cuando** carga, **entonces** muestra empty state con CTA.
    - *Verification Test:* `apps/frontend/src/components/**/*.test.tsx` (Vitest)
  - [x] **AC-24:** **Dado** teclado, **cuando** se navega, **entonces** el foco es visible y no hay scroll horizontal a 375px.
    - *Verification Test:* `apps/frontend/e2e/**` (Playwright)

---

## 4. UI/UX & AESTHETIC CONTRACT (`@ui-artisan` Gate)

- **Visual Direction:** Dark intelligence interface, sobria, alta densidad informativa, sin efectos superfluos.
- **Design Tokens (CSS Variables / Tailwind):**
  - Background Primary / Surface: `#070b12` / `#0d1420`
  - Text Primary / Muted: `#e8eef8` / `#93a4bd`
  - Accent Primary / Hover: `#38bdf8` / `#7dd3fc`
  - Semantic (Success / Warning / Danger): `#34d399` / `#fbbf24` / `#f87171`
  - Typography (Display / Body / Mono): `Inter`, `Inter`, `JetBrains Mono`
- **Mandatory UI States (100% de vistas con datos):**
  - [x] **Loading State:** skeletons estructurales con `aria-busy`.
  - [x] **Empty State:** mensaje claro + CTA primario.
  - [x] **Error State:** banner recuperable con `Retry`.
- **Responsiveness & Accessibility:**
  - [x] Layout funcional sin scroll horizontal en `375px`, `768px` y `1440px`.
  - [x] Contraste WCAG AA (`4.5:1`) y `focus-visible`.

---

## 5. EDGE CASES & ERROR HANDLING MATRIX

| Scenario | Trigger | Expected System Behavior | HTTP Status |
| :--- | :--- | :--- | :--- |
| Payload malformado | JSON inválido o tipos incorrectos | Rechazo con sobre de error y campo afectado | `400`/`422` |
| Token expirado/ausente | Petición a ruta protegida sin sesión | 401 con sobre de error; sin filtrar detalles | `401` |
| Acceso cruzado (IDOR) | VIEWER solicita TLP:RED | Denegación explícita; no revela existencia | `403` |
| Rate Limit excedido | Más de N peticiones/minuto en auth/API | 429 + `Retry-After` | `429` |
| Fallo de base de datos | Timeout o caída | 503 controlado, log interno sin stack trace al cliente | `503` |
| Sensor no autorizado | Telemetría de sensor desconocido | Rechazo fail-closed y alerta de auditoría | `403` |
| Prompt injection | Documento con instrucciones al sistema | Cuarentena, no ejecutar herramientas, marcar evidencia | `422` |
| Evidencia alterada | Hash no coincide | `valid=false`, eslabón roto y alerta | `200` con estado |
| Sin evidencia suficiente | Consulta RAG sin soporte | Abstención explícita, cero fuentes inventadas | `200` con `abstained=true` |
