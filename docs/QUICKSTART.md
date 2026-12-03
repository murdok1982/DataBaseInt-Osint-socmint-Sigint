# Quickstart (desarrollo)

## Backend

```bash
cd apps/backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
export VAULT_SIGNING_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export SIGINT_PSEUDONYM_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m pytest -q
uvicorn app.main:app --reload --port 8000
```

Documentación interactiva: `http://127.0.0.1:8000/docs`. Salud: `/api/v1/info`.

## Frontend

```bash
cd apps/frontend
npm ci
npm run dev          # http://localhost:3000
npm run test         # Vitest
npm run build        # producción
npm run test:e2e     # Playwright (requiere build)
```

Rutas del Command Center: `/missions`, `/sources`, `/evidence`, `/correlation`,
`/graphrag`, `/reports`, `/geoint`, `/hypotheses`, `/temporal`, `/agents`,
`/audit`, `/health`.

## Contratos y auditoría

```bash
python scripts/audit_sdd.py
REQUIRE_CONTRACT_VALIDATORS=1 bash scripts/validate-contracts.sh
pip-audit -r apps/backend/requirements.txt -r apps/informant-agent/requirements.txt
```

## Sin Docker

Los tests de `tests/v3/db` se omiten (`SKIPPED`) y **no** cuentan como
superados. Para ejecutarlos: `docker compose -f deploy/docker-compose.prod.yml`
y el workflow `v3-db`.
