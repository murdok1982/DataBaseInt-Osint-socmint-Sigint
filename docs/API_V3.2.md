# API v3.2 — Guía rápida

Base: `/api/v1` · Auth: `Authorization: Bearer <JWT>` o `X-API-Key` (solo M2M).
Errores: `{ "error": { "code": "...", "message": "..." } }`.

## Misiones (DIRECTOR_CELL)

| Método | Ruta | Rol | Operación |
| :--- | :--- | :--- | :--- |
| POST | `/missions` | ANALYST+ | `createMission` |
| GET | `/missions` | VIEWER+ | `listMissions` |
| GET | `/missions/{id}` | VIEWER+ | `getMission` |
| POST | `/missions/{id}/transition` | ANALYST+ | `transitionMission` |
| POST | `/missions/{id}/tasks` | ANALYST+ | `scheduleMissionTask` |
| GET | `/missions/{id}/tasks` | VIEWER+ | `listMissionTasks` |
| GET | `/missions/{id}/audit` | ANALYST+ | `listMissionAudit` |

Estados: `DRAFT → APPROVED → ACTIVE → PAUSED → COMPLETED/CANCELLED → ARCHIVED`.
Una transición inválida devuelve `409 CONFLICT`.

## Fuentes y fusión

| Método | Ruta | Rol | Operación |
| :--- | :--- | :--- | :--- |
| POST | `/sources/evaluate` | ANALYST+ | `evaluateSources` |
| GET | `/sources` | VIEWER+ | `listSources` |
| POST | `/fusion/correlate` | ANALYST+ | `correlateObservations` |

`correlateObservations` devuelve `status=CANDIDATE`, `confidence=null` y
`requires_human_review=true`. No es una atribución de identidad.

## SIGINT restringido

| Método | Ruta | Rol | Operación |
| :--- | :--- | :--- | :--- |
| POST | `/sigint/events` | ANALYST+ | `ingestSigintEvent` |
| GET | `/sigint/sensors` | VIEWER+ | `listSigintSensors` |

Requiere sensor autorizado, misión y finalidad. Rechaza `sms_body`, `call_audio`,
`content` y cualquier contenido privado. Devuelve `masked_value` + `token`.

## RAG, informes y agentes

| Método | Ruta | Rol | Operación |
| :--- | :--- | :--- | :--- |
| POST | `/rag/answer` | VIEWER+ | `answerRag` |
| POST | `/reports/generate` | ANALYST+ | `generateReport` |
| GET | `/agents` | ADMIN | `listAgentProfiles` |

RAG aplica el clearance del rol y se abstiene (`abstained=true`) sin evidencia.
Un juicio `FACT` sin evidencia en el informe devuelve `422`.

## Evidence Vault

| Método | Ruta | Rol | Operación |
| :--- | :--- | :--- | :--- |
| POST | `/evidence/vault` | ANALYST+ | `appendEvidence` |
| GET | `/evidence/vault` | VIEWER+ | `listVaultEvidence` |
| POST | `/evidence/manifests` | ANALYST+ | `createEvidenceManifest` |

`appendEvidence` recibe `content_base64` (máx. 5 MB) y devuelve el eslabón.
`listVaultEvidence` incluye el estado de la cadena. El manifiesto exige
`VAULT_SIGNING_KEY`; si falta, devuelve `503` (fail-closed).
