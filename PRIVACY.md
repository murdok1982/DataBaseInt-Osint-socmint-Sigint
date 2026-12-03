# Privacy & Data Governance — OSINT NEXUS

## 1. Principios

- **Purpose limitation:** toda ingesta exige misión, finalidad y base jurídica.
- **Data minimization:** solo se recoge lo necesario para el PIR/EEI.
- **Lawfulness:** HUMINT y SIGINT requieren autorización y supervisión humana.
- **Storage limitation:** retención por política y revisión jurídica.
- **Integrity & confidentiality:** TLP, RLS, cifrado y auditoría.
- **Accountability:** actor, misión, finalidad y decisiones registradas.

## 2. Datos tratados

Evidencia documental, observables técnicos, selectores de telecomunicaciones
autorizados, coordenadas aproximadas, metadatos de fuente, hipótesis y análisis.
No se implementa interceptación de comunicaciones privadas ni seguimiento no
autorizado.

## 3. Base jurídica

Cada `PurposeContext` exige `mission_id`, `purpose`, `legal_basis` y
`operator_id`. La base jurídica debe documentarse antes de la captura; si falta,
la operación falla cerrada. La autorización puede tener ventana temporal y
`assert_active()` la valida.

## 4. Minimización y pseudonimización

- Selectores sensibles se enmascaran (`mask_selector`) y pseudonimizan con
  HMAC-SHA256 + contexto (`Pseudonymizer`).
- Prohibido usar SHA-256 simple de teléfonos/correos como protección.
- Los tokens permiten deduplicar sin revelar el valor original.
- La UI muestra la máscara; el valor en claro no se serializa en la API SIGINT.

## 5. TLP

Lattice `TLP:CLEAR < GREEN < AMBER < AMBER+STRICT < RED`. Un resultado nunca es
menos restrictivo que sus evidencias (`enforce_result_tlp`). El clearance del rol
se aplica en backend y RAG; el cliente no lo declara.

## 6. Retención y borrado

- Políticas por tipo, TLP y base jurídica.
- `EXPIRED`/`REVIEW` requieren aprobación humana; no hay borrado automático.
- El borrado conserva manifiesto/hashes y trazabilidad; los bytes se sobrescriben
  según plan (`DeletionPlan`) cuando legalmente proceda.
- Una corrección analítica no modifica el original.

## 7. Derechos y transparencia

- Registrar solicitudes de acceso/rectificación/supresión y resolverlas con
  revisión jurídica.
- No usar datos personales para atribuciones automáticas ni decisiones con
  efectos significativos sin humano.
- Documentar limitaciones y fuentes en cada informe.

## 8. Compartición y exportación

- Exportación sujeta a rol, TLP, misión y finalidad (`require_export`).
- TLP:RED/AMBER+STRICT solo ADMIN.
- STIX/GeoJSON conservan TLP y marcan posiciones aproximadas.

## 9. Incidentes de privacidad

Notificar según normativa aplicable, preservar evidencia, evaluar riesgo y
documentar medidas. No ocultar incidentes para mantener un pipeline verde.
