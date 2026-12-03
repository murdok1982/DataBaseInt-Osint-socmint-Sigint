# Disaster Recovery

> Los objetivos RPO/RTO son **propuestas de ingeniería**, no mediciones. Deben
> validarse con un simulacro real antes de producción.

## 1. Objetivos propuestos

| Activo | RPO propuesto | RTO propuesto | Método |
| :--- | :--- | :--- | :--- |
| PostgreSQL validado | 15 min | 2 h | WAL archiving + base backup cifrado |
| Evidence Vault | 5 min | 1 h | Blobs + ledger + checkpoints externos |
| Neo4j (compatibilidad) | 24 h | 4 h | `neo4j-admin backup` + restore |
| Redis/Celery | 0 (efímero) | 30 min | Recrear cola; tareas idempotentes |
| Configuración | 0 | 30 min | Secretos en gestor externo; IaC versionada |

## 2. Backups

- `deploy/scripts/backup.sh` cifra con GnuPG AES-256; passphrase en archivo 0600
  fuera del repositorio.
- Backups fuera del host y con retención definida (`BACKUP_RETENTION_DAYS`).
- El vault debe copiarse con el ledger, blobs y checkpoints; sin checkpoints no se
  detecta truncamiento.
- Probar restauración periódicamente y registrar la evidencia.

## 3. Restauración

1. Aislar el host; no arrancar servicios que puedan escribir.
2. Restaurar PostgreSQL y verificar `pg_restore --list` / checksums.
3. Restaurar blobs + ledger + checkpoints; ejecutar `EvidenceVault.verify()`.
4. Restaurar Neo4j si `GRAPH_BACKEND=neo4j`; reconciliar con PostgreSQL.
5. Arrancar backend sin tráfico; ejecutar smoke tests y `audit_sdd.py`.
6. Abrir tráfico gradualmente y monitorizar.

## 4. Escenarios

| Escenario | Acción |
| :--- | :--- |
| Corrupción de un blob | Restaurar el blob desde backup; la cadena señalará el eslabón. |
| Truncamiento del ledger | Comparar con checkpoint externo; restaurar el tramo perdido. |
| Pérdida de clave HMAC | No se pueden verificar firmas antiguas; rotar y documentar. |
| Pérdida total de DB | Restaurar PostgreSQL; Neo4j se reconstruye desde la proyección. |
| Ransomware | Host aislado, backups inmutables, no pagar; reconstruir desde cero. |

## 5. Simulacros

- Trimestral: restore de PostgreSQL + verificación de cadena.
- Semestral: pérdida total simulada en entorno aislado.
- Registrar fechas, resultados y lecciones aprendidas; un simulacro no ejecutado
  se marca `NOT_EXECUTED`, no `PASS`.
