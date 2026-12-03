# ADR-003 — El LLM no accede a SQL, secretos ni almacenamiento de evidencia

- **Estado:** Aceptado
- **Fecha:** 2026-12-03
- **Contexto:** Un modelo puede alucinar, ser manipulado por un documento o
  intentar exfiltrar datos. La plataforma debe funcionar en local y con proveedores
  externos opcionales.

## Decisión

El LLM solo ejecuta herramientas de una allowlist explícita por perfil. Toda
salida se valida contra JSON Schema. El documento se delimita como
`UNTRUSTED_DOCUMENT`; si se detectan instrucciones dirigidas al sistema, se
cuarentena y no se llama al proveedor. El modelo no recibe SQL, claves, rutas
internas ni bytes de evidencia.

## Consecuencias

- Las herramientas se ejecutan fuera del LLM, con autorización y auditoría.
- Un fallo de esquema produce `SCHEMA_INVALID`; no hay reintentos infinitos.
- Presupuesto de tokens, timeout y rate limit por agente.
- Los proveedores locales (`echo`, Ollama, OpenAI-compatible) permiten no enviar
  datos sensibles a terceros.

## Verificación

`tests/v32/test_ai_orchestrator.py` (inyección, esquema, allowlist, presupuesto,
timeout, rate limit) y `docs/AGENT_ARCHITECTURE.md`.
