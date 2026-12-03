# Cadena de evidencia (Evidence Chain)

## 1. Garantía

El vault garantiza que **los bytes y los metadatos no han cambiado** desde la
captura. No decide si la evidencia es admisible: eso corresponde a ATENEA y al
revisor humano.

## 2. Canonicalización

- El registro se serializa con claves ordenadas, separadores `,`/`:`, UTF-8 y
  `default=str` para tipos no JSON.
- Campos que participan en el hash: `evidence_id`, `kind`, `content_sha256`,
  `prev_hash`, `mission_id`, `source_id`, `tlp`, `captured_at`, `size_bytes`,
  `mime_type`, `metadata`, `supporting_evidence_ids`, `canonicalization`.
- `chain_hash = SHA256(prev_hash + 0x1f + canonical_json(registro))`.

## 3. Estructura

```text
ledger.jsonl  (append-only; un eslabón por línea)
blobs/<evidence_id>.bin  (bytes originales)
checkpoints  (hash del último eslabón, firmado con HMAC)
manifests    (foto de un lote + firma HMAC)
```

El almacén JSONL escribe con `O_APPEND` y `fsync`. En producción se sustituye por
almacenamiento WORM/objeto inmutable con la misma interfaz. Las claves de firma
**no** se guardan junto a los datos que firman.

## 4. Verificación

`EvidenceVault.verify()` recorre la cadena y devuelve el **primer** eslabón roto:

- `prev_hash` no coincide → cadena alterada/truncada.
- `chain_hash` recalculado no coincide → metadatos alterados.
- SHA-256 del blob no coincide → bytes manipulados.
- `expected_last_hash` distinto → discrepancia con checkpoint externo.

`verify_record(id)` verifica un único registro sin recorrer toda la cadena.

## 5. Manifiestos y checkpoints

- El manifiesto incluye entradas `(evidence_id, content_sha256, chain_hash, kind,
  tlp, captured_at)`, versiones de modelo y `manifest_sha256`.
- La firma HMAC-SHA256 cubre `manifest_sha256 + signer + algorithm`; si cambia
  cualquier entrada, la firma deja de verificar.
- El checkpoint firma `(sequence, chain_hash, created_at, signer)` y detecta
  truncamiento del ledger.

## 6. Pruebas

`apps/backend/tests/v32/test_evidence_vault.py` cubre:

- cadena válida y persistencia JSONL;
- manipulación de bytes, metadatos y truncamiento;
- manifiesto reproducible y firma inválida con clave distinta;
- checkpoint válido y detección de borrado de eslabones.

## 7. Límites

- No hay WORM físico ni KMS/HSM en este entorno; se documenta como riesgo
  residual.
- El reloj de captura depende del sensor; la bitemporalidad del grafo separa
  validez de registro.
- La verificación periódica y el re-anclaje de checkpoints requieren operación
  programada (ver `OPERATIONS_RUNBOOK.md`).
