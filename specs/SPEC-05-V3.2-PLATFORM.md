# SPEC-05 — Plataforma OSINT NEXUS 3.2 (Multi-INT, evidencia y gobierno)

> **Estado:** APROBADA TÉCNICAMENTE / PENDIENTE DE RATIFICACIÓN HUMANA
> **Versión:** 3.2.0 · **Fecha:** 2026-12-03 · **Autor:** Orquestador SDD
> **Base:** `SPEC-01`..`SPEC-04` v3.1, `SPEC-GAP-001`, `.factory/SPEC.md`
> **Naturaleza:** aditiva; no deroga los contratos sellados v3.1.

## 1. Alcance

Esta spec autoriza los módulos v3.2: DIRECTOR_CELL, Source Intelligence, fusión
multi-INT, Entity Resolution v4, SIGINT restringido, orquestador IA, RAG híbrido,
gobierno de datos, informes, interoperabilidad y las vistas del Command Center.
No autoriza despliegue productivo, cutover de datos, cambios de retención ni
ampliación de recopilación personal.

## 2. Requisitos EARS

### R-01 — Evidencia
- **WHEN** se añade evidencia, **THEN** el sistema SHALL calcular SHA-256 y
  encadenarla al eslabón anterior.
- **IF** un byte o metadato cambia, **THEN** la verificación SHALL devolver el
  primer eslabón inválido.
- **WHEN** se firma un manifiesto, **THEN** la clave SHALL estar fuera del
  almacenamiento de evidencia y la firma SHALL cubrir el hash canónico.

### R-02 — Misión
- **WHEN** se crea una misión, **THEN** SHALL nacer en `DRAFT` con propósito y
  base jurídica.
- **IF** una transición no está permitida, **THEN** SHALL rechazarse con conflicto.
- **WHEN** una tarea falla, **THEN** SHALL reintentarse con backoff acotado o ir a
  la DLQ; el circuit breaker SHALL bloquear reintentos en bucle.

### R-03 — Fuentes
- **WHEN** varias referencias comparten contenido o fuente primaria, **THEN**
  SHALL contarse como una sola confirmación independiente.

### R-04 — Fusión
- **WHEN** se correlacionan observaciones, **THEN** el resultado SHALL ser
  `CANDIDATE`, con evidencia de apoyo/contradicción, explicación y
  `requires_human_review=true`; `confidence` SHALL ser `null`.
- **IF** no hay ventana/precisión suficiente, **THEN** SHALL abstenerse o marcar la
  limitación, sin inventar proximidad exacta.

### R-05 — Entity Resolution
- **WHEN** dos entidades comparten solo alias/nombre/contexto, **THEN** el
  resultado SHALL ser `NEEDS_REVIEW`, nunca una fusión.
- **IF** hay identificadores fuertes contradictorios, **THEN** SHALL conservar la
  contradicción y no proponer fusión.

### R-06 — SIGINT
- **WHEN** se ingesta telemetría, **THEN** SHALL verificarse sensor, misión,
  finalidad y vigencia; si falla, SHALL rechazarse.
- **IF** el payload contiene contenido de comunicaciones, **THEN** SHALL rechazarse.
- **WHEN** se serializa un selector, **THEN** SHALL mostrarse enmascarado y con
  token HMAC, nunca en claro.

### R-07 — IA
- **WHEN** un documento contiene instrucciones dirigidas al sistema, **THEN** SHALL
  cuarentenarse y no llamar al proveedor.
- **IF** la salida no cumple el esquema o usa una herramienta no autorizada,
  **THEN** SHALL rechazarse sin ejecución.
- **WHEN** se usa un proveedor local, **THEN** los datos SHALL poder permanecer en
  la infraestructura propia.

### R-08 — RAG
- **IF** no hay evidencia suficiente, **THEN** la respuesta SHALL abstenerse.
- **IF** una cita no existe en la evidencia recuperada, **THEN** SHALL eliminarse o
  marcarse como no verificada.

### R-09 — Gobierno
- **WHEN** se fusionan evidencias, **THEN** el TLP del resultado SHALL ser al menos
  tan restrictivo como el máximo de sus evidencias.
- **WHEN** se pseudonimiza PII, **THEN** SHALL usarse HMAC con clave, no hash simple.

### R-10 — Informes e interoperabilidad
- **WHEN** se genera un informe, **THEN** SHALL incluir secciones obligatorias,
  manifiesto y hash reproducible.
- **WHEN** se exporta STIX 2.1, **THEN** el bundle SHALL tener `type=bundle`,
  `spec_version=2.1` e IDs deterministas.

### R-11 — Frontend
- **WHEN** una vista no tiene datos, **THEN** SHALL mostrar empty state con CTA.
- **WHEN** una operación falla, **THEN** SHALL mostrar error recuperable.
- **WHEN** se navega con teclado, **THEN** el foco SHALL ser visible.

## 3. Criterios de Aceptación

| ID | Criterio | Verificación |
| :--- | :--- | :--- |
| AC-25 | Cadena de evidencia detecta manipulación y truncamiento | `tests/v32/test_evidence_vault.py` |
| AC-26 | Misión rechaza transición inválida y respeta reintentos/DLQ | `tests/v32/test_mission_orchestrator.py` |
| AC-27 | Republicaciones cuentan como una fuente independiente | `tests/v32/test_source_intelligence.py` |
| AC-28 | Correlación devuelve `CANDIDATE`, `confidence=null` y revisión | `tests/v32/test_multiint_correlation.py` |
| AC-29 | Alias compartido no produce fusión automática | `tests/v32/test_entity_resolution_v4.py` |
| AC-30 | Sensor no autorizado y contenido privado se rechazan | `tests/v32/test_sigint.py` |
| AC-31 | Prompt injection se cuarentena y no se ejecutan herramientas | `tests/v32/test_ai_orchestrator.py` |
| AC-32 | RAG se abstiene sin evidencia y elimina citas inventadas | `tests/v32/test_rag.py` |
| AC-33 | TLP no se degrada y PII usa HMAC | `tests/v32/test_governance.py` |
| AC-34 | Informe reproducible y bundle STIX válido | `tests/v32/test_reporting.py`, `test_interop.py` |
| AC-35 | Rutas v3.2 respetan RBAC y el contrato | `tests/v32/test_api_v32.py`, `scripts/audit_sdd.py` |
| AC-36 | Vistas con estados y build de producción | `npm run test`, `npm run build` |

## 4. Riesgos y límites

- Persistencia v3.2 en proceso; adaptadores PostgreSQL pendientes.
- Sello v3.2.0 provisional; requiere ratificación humana.
- Testcontainers/PostGIS y E2E dependen de CI; no se declaran verdes localmente.
- Claves de firma en entorno; KMS/HSM pendiente antes de producción.
