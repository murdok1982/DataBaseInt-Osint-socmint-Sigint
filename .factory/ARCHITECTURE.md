# SYSTEM ARCHITECTURE & DESIGN SYSTEM BLUEPRINT

- **Project Name:** OSINT NEXUS 3.2 — Multi-INT Intelligence Fusion & Evidence Platform
- **Architecture Status:** `REVISED_BY_CIRCUIT_BREAKER` (v3.1 → v3.2, aditivo)
- **Primary Runtime & Stack:** Python 3.12+ · FastAPI · Pydantic v2 · PostgreSQL 16 + PostGIS + pgvector · Neo4j 5 (compatibilidad) · Next.js 15 · TypeScript strict · Tailwind · Cytoscape · MapLibre GL · Docker Compose
- **Last Updated By:** `@architect` (Orquestador)

---

## 1. TECH STACK & PINNED DEPENDENCIES

| Layer | Technology / Package | Version | Purpose & Architectural Justification |
| :--- | :--- | :--- | :--- |
| **Frontend / UI** | Next.js + React + Tailwind + Cytoscape + MapLibre GL | `15.5.28` / `19.1.10` / `^3.4` / `^3.30` / `^6.16` | Dashboard de alta densidad, grafo multicapa y GEOINT |
| **Backend / API** | FastAPI + Starlette + Uvicorn | `0.165.1` / `1.10.0` / `>=0.30` | API tipada, OpenAPI 3.1, rendimiento async |
| **Validation** | Pydantic v2 + JSON Schema 2020-12 | `>=2.9` / `>=4` | Validación estricta en frontera; contratos inter-agente |
| **Database / ORM** | PostgreSQL 16 + PostGIS + pgvector | `pgvector/pgvector:pg16` + PostGIS | Fuente de verdad relacional, geoespacial y vectorial; RLS |
| **Graph compatibility** | Neo4j 5 Enterprise (opcional) | `5.x` | Proyección de lectura mientras `GRAPH_BACKEND=dual`; no fuente de verdad |
| **Auth & Crypto** | PyJWT + Argon2id + HMAC-SHA256 | `>=2.8` / `>=23` / stdlib | JWT corto, hashing de contraseñas, atestación de decisiones |
| **Testing & QA** | pytest + pytest-cov + Vitest + Playwright + axe-core | `>=8` / `>=5` / `4.1` / `1.62` | Unitarias, integración, E2E y accesibilidad |
| **Orquestación** | Celery + Redis | `>=5` / `>=5` | Ingesta asíncrona; Redis sin exposición |
| **Observabilidad** | Prometheus client + logs JSON | `>=0.20` | Métricas internas y auditoría |

**Regla de dependencias:** toda subida de versión exige ejecutar la suite completa, `pip-audit` y revisar los tests de seguridad afectados. No se silencian CVEs.

---

## 2. DIRECTORY & MODULE TOPOLOGY

> **Regla para `@builder`:** Prohibido crear archivos fuera de esta estructura sin actualizar primero este árbol.

```text
apps/
├── backend/
│   ├── app/
│   │   ├── api/v1/              # Rutas del contrato OpenAPI
│   │   ├── core/                # Config, RBAC, auth, auditoría, métricas
│   │   ├── db/                  # Repositorios Neo4j/PostgreSQL, atestación
│   │   ├── schemas/             # Pydantic / JSON Schema
│   │   ├── services/
│   │   │   ├── evidence_vault/  # Hash chain, manifiestos, checkpoints
│   │   │   ├── missions/        # DIRECTOR_CELL: estados, scheduler, DLQ
│   │   │   ├── sources/         # Source Intelligence Engine
│   │   │   ├── fusion/          # Almirantazgo, correlación multi-INT
│   │   │   ├── entity_resolution/ # Señales y propuestas explicables
│   │   │   ├── sigint/          # Sensores, autorización, normalización
│   │   │   ├── ai/              # Orquestador LLM, guardrails, perfiles
│   │   │   ├── rag/             # Hybrid RAG / GraphRAG
│   │   │   ├── governance/      # TLP, propósito, retención, pseudonimización
│   │   │   ├── reporting/       # Informes reproducibles
│   │   │   └── interop/         # STIX 2.1, MITRE, GeoJSON
│   │   └── workers/             # Celery
│   └── tests/v32/               # Suite de aceptación v3.2
├── frontend/
│   └── src/
│       ├── app/                 # Vistas (missions, evidence, sources, …)
│       ├── components/          # UI de dominio y primitivas
│       ├── lib/                 # Tokens, formateadores, helpers
│       └── services/            # Cliente API tipado
├── informant-agent/             # Informante IA M2M
└── agents/hermes/               # Harness HERMES
contracts/                       # Contratos sellados (OpenAPI, JSON Schema, DDL)
migrations/                      # DDL versionado
deploy/                          # Compose, Nginx, Postgres, backups
docs/                            # Arquitectura, modelo de datos, runbooks
docs/audit/                      # Auditoría forense FASE 0
.factory/                        # Estado SDD de esta ejecución
scripts/                         # Auditoría y migración
```

---

## 3. DATA LAYER & SCHEMA CONTRACTS

### Entity: `staging.raw_evidence_vault` (capa 1, append-only)

| Column | Type | Constraints | Security / Notes |
| :--- | :--- | :--- | :--- |
| `evidence_id` | UUID | PRIMARY KEY | UUIDv7 ordenado temporalmente |
| `content_sha256` | CHAR(64) | NOT NULL | SHA-256 de bytes originales |
| `prev_hash` | CHAR(64) | NOT NULL | Hash chain por misión/ledger |
| `chain_hash` | CHAR(64) | NOT NULL | `SHA256(prev_hash ‖ canonical_manifest)` |
| `tlp` | ENUM TLP | NOT NULL | Clasificación por dato |
| `mission_id` | UUID | FK misión | Trazabilidad de propósito |
| `supporting_evidence_ids` | UUID[] | NOT NULL | Trazabilidad doble |
| `captured_at` | TIMESTAMPTZ | NOT NULL | Tiempo de captura |
| `revoked` | BOOLEAN | DEFAULT FALSE | Solo revocación lógica |

### Entity: `intel.mission` (capa de dirección)

| Column | Type | Constraints | Security / Notes |
| :--- | :--- | :--- | :--- |
| `mission_id` | UUID | PRIMARY KEY | — |
| `state` | ENUM | `DRAFT…ARCHIVED` | Transiciones validadas por servicio |
| `purpose` | TEXT | NOT NULL | Finalidad registrada |
| `legal_basis` | TEXT | NOT NULL para HUMINT | Base jurídica documentada |
| `created_by` | TEXT | NOT NULL | Identidad no repudiable |
| `tlp` | ENUM TLP | NOT NULL | Clasificación de la misión |
| `deadline` | TIMESTAMPTZ | NULL | Control de tiempos |

### Entity: `intel.source_registry`

| Column | Type | Constraints | Security / Notes |
| :--- | :--- | :--- | :--- |
| `source_id` | UUID | PRIMARY KEY | — |
| `category` | TEXT | NOT NULL | OSINT/SOCMINT/HUMINT/SIGINT/GEOINT |
| `reliability` | CHAR(1) | `A-F` | Fiabilidad histórica |
| `independence_key` | TEXT | NOT NULL | Agrupa republicaciones |
| `last_validated_at` | TIMESTAMPTZ | NOT NULL | Frescura |
| `terms_of_use` | TEXT | NOT NULL | Condiciones de uso |

---

## 4. API & SERVER CONTRACTS

| Method | Endpoint | Auth / Role | Input Schema | Success Response | Error Codes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| POST | `/api/v1/missions` | ANALYST/ADMIN | `MissionCreate` | `201 Mission` | `400, 401, 403, 422` |
| GET | `/api/v1/missions/{id}` | VIEWER+ | — | `200 Mission` | `401, 403, 404` |
| POST | `/api/v1/missions/{id}/transition` | ANALYST/ADMIN | `MissionTransition` | `200 Mission` | `409, 422` |
| POST | `/api/v1/sources/evaluate` | ANALYST/ADMIN | `SourceEvaluationRequest` | `200 SourceEvaluation` | `401, 403, 422` |
| POST | `/api/v1/fusion/correlate` | ANALYST/ADMIN | `CorrelationRequest` | `200 CorrelationResult` | `401, 403, 422` |
| POST | `/api/v1/sigint/events` | ANALYST/ADMIN | `SigintIngestRequest` | `201 SigintEvent` | `403, 422` |
| GET | `/api/v1/sigint/sensors` | VIEWER+ | — | `200 SensorList` | `401, 403` |
| POST | `/api/v1/rag/answer` | VIEWER+ | `RagQuery` | `200 RagAnswer` | `401, 403, 422` |
| POST | `/api/v1/reports/generate` | ANALYST/ADMIN | `ReportRequest` | `201 Report` | `401, 403, 422` |
| GET | `/api/v1/agents` | ADMIN | — | `200 AgentProfileList` | `401, 403` |
| POST | `/api/v1/evidence/manifests` | ANALYST/ADMIN | `ManifestRequest` | `201 SignedManifest` | `401, 403, 422` |

Todos los endpoints nuevos son **aditivos**; se re-sella el contrato como v3.2.0 provisional y se exige ratificación humana antes de producción.

---

## 5. UI DESIGN SYSTEM (`@ui-artisan` CONTRACT)

- **Aesthetic Personality:** Precisión técnica, alto contraste, superficies en capas sutiles, densidad informativa sin ruido.
- **Color Tokens (globals.css):**
  - `--bg-canvas: #070b12` | `--bg-surface: #0d1420` | `--bg-elevated: #121c2b`
  - `--border-subtle: #1e2a3d` | `--border-strong: #2f4260`
  - `--text-primary: #e8eef8` | `--text-secondary: #b7c5da` | `--text-muted: #93a4bd`
  - `--accent-primary: #38bdf8` | `--accent-foreground: #04121f`
  - `--status-success: #34d399` | `--status-warning: #fbbf24` | `--status-danger: #f87171`
- **Typography & Rhythm:**
  - Font Sans: `Inter` | Font Mono: `JetBrains Mono`
  - Escala espacial estricta: múltiplos de 4px (`gap-2`, `gap-4`, `p-6`, `p-8`).
  - Radios: `--radius-sm: 6px`, `--radius-md: 10px`, `--radius-lg: 14px`.
- **Mandatory Component Standards:**
  - Todo formulario muestra validación inline y `aria-busy="true"` durante el envío.
  - Toda lista asíncrona implementa `Skeleton`, `EmptyState` y `ErrorBanner` con `Retry`.
  - Nada de animaciones > 200 ms ni gradientes decorativos.

---

## 6. SECURITY & INFRASTRUCTURE HARDENING

- **Authentication & Sessions:** JWT `HS256` de 15 min + refresh 7 días; cookie `HttpOnly; Secure; SameSite=Strict`; Argon2id para contraseñas y API Keys.
- **Authorization (Anti-IDOR):** RBAC por `operationId`, TLP clearance por rol, RLS en PostgreSQL y comprobación de misión/propósito en cada consulta.
- **HTTP Security Headers (Middleware global):** CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, HSTS en Nginx.
- **Error Handling & Logging:** handler centralizado; al cliente solo `{error:{code,message}}`; logs internos con `requestId`, sin secretos ni PII.
- **Egress:** `internal_intel_net` + egress gateway controlado para proveedores LLM; no se considera `internal:true` suficiente por sí solo.
- **Evidence:** claves de firma fuera del almacenamiento de evidencia; WORM/retención protegida cuando esté disponible; verificación periódica.

---

## 7. ARCHITECTURAL DECISION RECORDS (ADR) & CIRCUIT BREAKER LOG

- **ADR-001:** PostgreSQL 16 + pgvector como fuente de verdad; Neo4j queda como proyección de lectura opcional (`GRAPH_BACKEND=neo4j|postgres|dual`). No se elimina Neo4j sin paridad, migración, reconciliación, rendimiento, rollback y compatibilidad demostrados.
- **ADR-002:** Evidence Vault separa bytes originales, metadatos de adquisición, extracciones, anotaciones, propuestas y conocimiento validado. Una corrección analítica nunca modifica el original.
- **ADR-003:** El LLM no accede directamente a SQL, secretos, claves ni almacenamiento de evidencia. Solo ejecuta herramientas de una allowlist con validación de esquema.
- **ADR-004:** Ninguna correlación produce atribución automática: toda coincidencia es `CANDIDATE` con evidencia de apoyo/contradicción y `requires_human_review=true`.
- **ADR-005:** El módulo SIGINT solo modela telemetría legalmente obtenida de sensores propios/autorizados o datos sintéticos; no implementa interceptación ni seguimiento.
- **ADR-006 (v3.2):** Los endpoints nuevos se implementan como capa aditiva sobre los servicios; el contrato v3.2.0 se sella provisionalmente y requiere ratificación humana antes del despliegue.
- **ADR-007 (v3.2):** FastAPI/Starlette se actualizan a versiones sin CVEs conocidas; la suite completa debe pasar antes de aceptar el cambio.

### Circuit Breaker

| Task ID | Attempt | Failure Symptom / Stack Trace Summary | Root Cause & Architectural Fix (`@architect`) |
| :--- | :--- | :--- | :--- |
| — | — | — | — |
