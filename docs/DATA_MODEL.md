# Modelo de datos (v3.2)

## 1. Capas

| Capa | Esquema | Propiedad | Inmutabilidad |
| :--- | :--- | :--- | :--- |
| Evidencia cruda | `staging.raw_intel_ledger` / `raw_evidence_vault` | HERMES/ARACNE/ARGOS/API | Append-only; SHA-256 y TLP |
| Metadatos de adquisición | `staging.*` | API/colectores | Se añaden; no se sobrescribe el original |
| Extracciones y anotaciones | `staging.*` / `intel.*` | NLP/analista | Versionadas y con evidencia |
| Propuestas | `staging.agent_proposals` | Agentes | Cuarentena + aprobación humana |
| Conocimiento validado | `intel.*` | Solo ATENEA | Revocación lógica (`revoked=true`), nunca DELETE |

## 2. Entidades principales

- `Person`, `Organization`, `CyberAsset`, `Location`, `Event`, `Account`,
  `Device`, `Observable`, `Infrastructure`, `IntelligenceReport`, `Mission`,
  `Analysis`, `Hypothesis`, `Evidence`.
- Relaciones: `ASSOCIATED_WITH`, `CONTROLS`, `OWNS`, `MEMBER_OF`, `LOCATED_AT`,
  `COMMUNICATES_WITH`, `USES`, `OBSERVED_AT`, `PARTICIPATED_IN`, `MENTIONS`,
  `CORROBORATES`, `CONTRADICTS`, `EXTENDS`, `RELATED_TO`.

Cada relación validada lleva: id, fuente, evidencias, fecha de observación,
periodo de validez, disciplina, fiabilidad, confianza, TLP, estado y auditoría.

## 3. Bitemporalidad

- `valid_from` / `valid_until`: cuándo es cierto en el mundo.
- `recorded_at` / `superseded_at`: cuándo lo supo el sistema.
- `revoked` + `revocation_reason`: nunca se borra el grafo validado.
- Consultas `as_of` filtran por validez, no por fecha de ingesta.

## 4. Evidence Vault

| Campo | Tipo | Regla |
| :--- | :--- | :--- |
| `evidence_id` | UUID | Único, sin reutilización |
| `kind` | enum | ORIGINAL / ACQUISITION_METADATA / EXTRACTION / ANNOTATION / PROPOSAL |
| `content_sha256` | char(64) | SHA-256 de los bytes originales |
| `prev_hash` | char(64) | Hash del eslabón anterior; génesis = 64 ceros |
| `chain_hash` | char(64) | `SHA256(prev_hash ‖ canonical_json(registro))` |
| `tlp` | enum | TLP:CLEAR/GREEN/AMBER/AMBER+STRICT/RED |
| `mission_id` | text | Finalidad y trazabilidad |
| `captured_at` | timestamptz | Tiempo de captura |
| `metadata` | JSONB | Canonicalizado para el hash |

## 5. Índices y rendimiento

- GiST/PostGIS para geografía; `pg_trgm` para texto; HNSW de pgvector para
  embeddings; B-tree temporales para `valid_from`/`observed_at`.
- Paginación por cursor; límites de profundidad y nodos en subgrafo.
- `EXPLAIN` de consultas nuevas pendiente en CI (ver `specs/TASKS.md`).

## 6. RLS y permisos

- `api_reader` es el rol de la API; el rol propietario solo administra.
- RLS por TLP/rol y por misión; `AI_INFORMANT` no lee el grafo.
- `SECURITY DEFINER` revisadas; `staging.attestation_keys` sin acceso para
  `api_reader`; la identidad del revisor se resuelve en servidor.
- La API de producción debe fallar si falta el DSN de mínimo privilegio; no se
  degrada silenciosamente al rol administrativo.

## 7. Retención y minimización

- Políticas por tipo de evidencia, TLP y base jurídica (`services/governance`).
- El borrado de evidencia requiere aprobación humana y conserva manifiesto/hashes.
- Los selectores sensibles se enmascaran y pseudonimizan con HMAC; no se usa
  SHA-256 simple de teléfonos/correos como protección.
