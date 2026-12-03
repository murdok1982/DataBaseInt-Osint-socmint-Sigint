# Operations Runbook

## 1. Salud

```bash
curl -fsS https://<host>/api/v1/info
curl -fsS http://<backend>:8000/metrics | head   # solo red interna
docker compose -f deploy/docker-compose.prod.yml ps
```

Señales de alerta: 5xx sostenidos, latencia de correlación, DLQ creciente,
circuit breaker abierto, cadena de evidencia inválida, 403/401 anómalos.

## 2. Misión atascada

1. Consultar `GET /api/v1/missions/{id}` y `/tasks`.
2. Revisar `last_error` y estado (`RETRY_WAIT`, `DEAD_LETTER`).
3. Si el worker murió, `recover_stale(lease_seconds)` reencola la tarea.
4. Si el circuit breaker está abierto, esperar el cooldown o corregir la causa;
   no forzar reintentos en bucle.
5. Toda intervención manual se registra con actor y motivo.

## 3. DLQ

- Inspeccionar `Scheduler.dead_letters()`.
- Corregir el fallo (fuente caída, esquema inválido, timeout).
- Reencolar solo con idempotency key distinta y aprobación; nunca duplicar efectos.

## 4. Evidencia alterada

1. **No borrar** el eslabón ni el blob.
2. Ejecutar verificación completa; identificar `first_invalid_evidence_id`.
3. Aislar el registro, comparar con backup/checkpoint externo.
4. Abrir incidente de seguridad; preservar bytes y logs.
5. Restaurar desde copia verificada y documentar la causa raíz.

## 5. Sensor SIGINT

- Revocar el sensor (`SensorRegistry.revoke`) y bloquear nuevas ingestas.
- Revisar eventos y finalidad/misión autorizada.
- Si hay contenido privado, tratar como incidente OPSEC y escalar.

## 6. Prompt injection

- La respuesta se cuarentena (`INJECTION_SUSPECTED`) y no se llama al proveedor.
- Revisar el documento, conservar evidencia y no reintentar con el mismo texto.
- Ajustar patrones solo con tests y revisión; no desactivar el guardrail.

## 7. Rotación de claves

- `JWT_SECRET_KEY`: rotar con ventana de convivencia; invalidar refresh antiguos.
- `DB_ATTESTATION_KEY`: coordinar con `staging.attestation_keys`; firmar nuevas
  decisiones con la clave nueva.
- `VAULT_SIGNING_KEY`: los manifiestos antiguos siguen verificables con la clave
  antigua; almacenar claves históricas en KMS.
- `SIGINT_PSEUDONYM_KEY`: rotar implica nuevos tokens; conservar mapping seguro
  para deduplicación histórica.

## 8. Backup/restore

Ver `docs/DISASTER_RECOVERY.md`. Un restore no probado se considera
`NOT_EXECUTED`; no se declara recuperación garantizada.

## 9.Contactos

- Responsable de seguridad: `<security@example.org>` (placeholder; definir antes
  de producción).
- Responsable de datos/protección: `<dpo@example.org>`.
- Guardia 24/7: definir según organización.
