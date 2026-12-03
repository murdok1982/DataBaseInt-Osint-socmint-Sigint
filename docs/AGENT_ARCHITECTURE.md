# Arquitectura de agentes (v3.2)

## 1. Célula de inteligencia

```text
DIRECTOR_CELL (misión · PIR · EEI · tasking)
   ├── HERMES  (HUMINT documental autorizado; human-in-the-loop)
   ├── ARACNE  (SOCMINT pasivo; comunidades, temas, cambios)
   └── ARGOS   (OSINT técnico/documental; registros públicos)
                     │
              Evidence Vault (ledger append-only)
                     │
                  ATENEA (fusión, ER, Almirantazgo, propuestas)
                     │
              Revisión humana (ANALYST/ADMIN)
                     │
              Grafo validado (solo ATENEA aplica)
```

**Reglas duras:** HERMES/ARACNE/ARGOS no escriben el grafo validado; DIRECTOR_CELL
no altera evidencia; ATENEA no aplica nada sin propuesta aprobada; el LLM no
sustituye al humano.

## 2. Perfiles de agente (12)

| Perfil | Rol | Herramientas principales |
| :--- | :--- | :--- |
| `mission_planner` | DIRECTOR_CELL | `get_mission`, `list_sources`, `create_task_plan` |
| `osint_analyst` | ARGOS | búsqueda, evidencia, propuestas |
| `socmint_analyst` | ARACNE | grafo de lectura, propuestas |
| `document_analyst` | HERMES | leer documento, extraer, proponer relación |
| `entity_resolution_analyst` | ATENEA | proponer merge (nunca ejecutarlo) |
| `graph_analyst` | ATENEA | subgrafo, alias/evasión |
| `temporal_analyst` | ATENEA | timeline, validez |
| `geoint_analyst` | ATENEA | correlación geoespacial |
| `cti_analyst` | ARGOS | infraestructura, dominios, certificados |
| `evidence_auditor` | ATENEA | verificar hashes/manifiestos |
| `fusion_analyst` | ATENEA | proponer fusión multi-INT |
| `report_generator` | ATENEA | construir informe, verificar citas |

Ningún perfil tiene `can_write_graph=true`; el campo existe y se rechaza.

## 3. Guardrails

- **Tool allowlist** por perfil; una herramienta fuera de la lista produce
  `TOOL_NOT_ALLOWED` antes de ejecutar nada.
- **JSON Schema estricto** sobre la salida; una salida inválida produce
  `SCHEMA_INVALID` sin reintentos infinitos.
- **Prompt injection:** el documento se delimita como `UNTRUSTED_DOCUMENT`; si se
  detectan instrucciones dirigidas al sistema, se cuarentena y no se llama al
  proveedor.
- **Presupuesto:** tokens de entrada/salida, timeout, rate limit por agente.
- **Sin acceso directo:** el LLM no recibe SQL, secretos, claves ni storage.
- **Proveedores:** `echo` offline (tests), Ollama, OpenAI-compatible (vLLM,
  llama.cpp server). La plataforma funciona en modo local sin enviar datos fuera.

## 4. Flujo de una propuesta

```text
agente → JSON validado → propuesta (staging.agent_proposals)
       → revisión humana (version, TLP, atestación HMAC)
       → aprobación/rechazo → ATENEA aplica si procede
       → auditoría + evidencia enlazada
```

Una aprobación **no** escribe el grafo por sí sola: autoriza; `apply` lo ejecuta
el worker de ATENEA fuera de la API.

## 5. Evaluación

`services/ai/evaluation.py` calcula precisión/recall/F1 de entidades y relaciones,
groundedness, citation accuracy, abstention accuracy, detección de contradicción,
latencia, coste y memoria. Un modelo no asciende a producción por impresiones
subjetivas.
