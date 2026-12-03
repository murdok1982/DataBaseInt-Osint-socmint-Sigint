# Despliegue

> **No se ha desplegado a producción.** Este documento describe el procedimiento
> y los gates; el despliegue real exige aprobación humana explícita.

## 1. Prerrequisitos

- Docker + Docker Compose v2.
- Host Linux hardened, TLS 1.3, firewall (solo 80/443).
- Gestor de secretos externo (no `.env` en repositorio).
- PostgreSQL 16 + PostGIS + pgvector (imagen `deploy/postgres/Dockerfile`).
- Node/Next para build del frontend (CI).
- Al menos 8 GB RAM para el stack completo; 16 GB recomendado para Neo4j.

## 2. Variables obligatorias

Copiar `deploy/.env.example` a `deploy/.env` (nunca versionar) y definir:

| Variable | Uso | Obligatoria |
| :--- | :--- | :--- |
| `JWT_SECRET_KEY` | Firma JWT (≥64 bytes aleatorios) | Sí |
| `POSTGRES_PASSWORD`, `API_DB_PASSWORD` | DB owner y rol de mínimo privilegio | Sí |
| `POSTGRES_V31_DSN` | DSN de `api_reader` para RLS | Sí (v3.1+) |
| `DB_ATTESTATION_KEY` | HMAC de decisiones (≥32 chars) | Sí |
| `VAULT_SIGNING_KEY` | HMAC de manifiestos de evidencia | Sí (v3.2) |
| `SIGINT_PSEUDONYM_KEY` | HMAC de selectores SIGINT | Sí (v3.2) |
| `NEO4J_PASSWORD`, `NEO4J_ACCEPT_LICENSE_AGREEMENT` | Neo4j Enterprise | Sí si `GRAPH_BACKEND=neo4j` |
| `INFORMANT_API_KEY` | API Key M2M | Sí para el informante |
| `PREFLIGHT_SECRET` | Firma del preflight token | Sí |
| `REDIS_URL`, `CELERY_BROKER_URL` | Cola | Sí para worker |

**Regla:** la API de producción debe fallar si falta el DSN de mínimo privilegio;
no se acepta degradación al rol propietario.

## 3. Redes y exposición

- `public_net`: solo Nginx, frontend y backend.
- `internal_intel_net`: PostgreSQL, Neo4j, Redis, worker, informant-agent.
- **Prohibido** añadir `ports:` a DB/Redis/worker. `internal: true` no sustituye
  una política de egreso: el worker usa egress controlado para LLM externos.
- Nginx: TLS 1.2/1.3, HSTS, CSP, `X-Frame-Options: DENY`, `nosniff`.

## 4. Orden de arranque

```bash
cp deploy/.env.example deploy/.env   # rellenar con el gestor de secretos
docker compose -f deploy/docker-compose.prod.yml config --quiet
docker compose -f deploy/docker-compose.prod.yml build
docker compose -f deploy/docker-compose.prod.yml up -d postgres redis
# Aplicar migraciones v3.1 en una base NUEVA (initdb) o el 20-*.sql en una existente.
docker compose -f deploy/docker-compose.prod.yml up -d backend worker informant-agent frontend nginx
```

Verificación:

```bash
curl -fsS https://<host>/api/v1/info
docker compose -f deploy/docker-compose.prod.yml ps
docker compose -f deploy/docker-compose.prod.yml logs --tail=100 backend
```

## 5. Migraciones y rollback

- v3.1 renombra tablas y crea la capa multi-INT. En un volumen nuevo se ejecuta
  `10-db-contract-v3.sql` y `20-db-contract-v3.1.sql`.
- En una base existente, aplicar solo `20-*.sql` con `ON_ERROR_STOP=1` y backup
  previo verificado.
- **Rollback:** restaurar backup cifrado + `GRAPH_BACKEND=neo4j`; no se borra el
  grafo validado. El rollback debe probarse antes del cutover.

## 6. Gates de producción

1. `ci` y `v3-db` verdes en GitHub Actions (incluye Testcontainers/PostGIS).
2. `pip-audit` / `npm audit` / gitleaks limpios.
3. DAST y escaneo de imágenes (Trivy) sin CRITICAL/HIGH abiertos.
4. Backup/restore probado y rollback documentado.
5. Aprobación humana del cutover, retención, permisos y claves externas.
