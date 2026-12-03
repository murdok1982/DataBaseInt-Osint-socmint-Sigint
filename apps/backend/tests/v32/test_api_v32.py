"""Tests de la API v3.2: RBAC, contrato y flujos de aceptación."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone

from app.core.rbac import Role
from app.services.governance.tlp import TLP
from app.services.rag.index import DocumentChunk
from app.services.sigint.synthetic import synthetic_sensor
from app.services.sources.registry import SourceCategory, SourceProfile
from tests.v32.conftest import auth_header

NOW = datetime.now(tz=timezone.utc)


def _create_mission(client, tokens, *, name: str = "Misión de prueba") -> dict:
    response = client.post(
        "/api/v1/missions",
        headers=auth_header(tokens[Role.ANALYST]),
        json={
            "name": name,
            "purpose": "Analizar infraestructura pública autorizada",
            "legal_basis": "Orden interna de prueba 2026-01",
            "tlp": "TLP:AMBER",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_missions_require_auth_and_role(client, tokens) -> None:
    assert client.get("/api/v1/missions").status_code == 401
    assert (
        client.post(
            "/api/v1/missions",
            headers=auth_header(tokens[Role.VIEWER]),
            json={
                "name": "X",
                "purpose": "Propósito suficientemente largo",
                "legal_basis": "Base legal",
            },
        ).status_code
        == 403
    )


def test_mission_lifecycle_and_task_audit(client, tokens) -> None:
    mission = _create_mission(client, tokens)
    mission_id = mission["mission_id"]
    assert mission["state"] == "DRAFT"

    for target in ("APPROVED", "ACTIVE"):
        response = client.post(
            f"/api/v1/missions/{mission_id}/transition",
            headers=auth_header(tokens[Role.ANALYST]),
            json={"target": target, "reason": f"pasar a {target}"},
        )
        assert response.status_code == 200, response.text

    task = client.post(
        f"/api/v1/missions/{mission_id}/tasks",
        headers=auth_header(tokens[Role.ANALYST]),
        json={"name": "recolectar", "payload": {"source": "public"}, "idempotency_key": "k1"},
    )
    assert task.status_code == 201, task.text
    duplicate = client.post(
        f"/api/v1/missions/{mission_id}/tasks",
        headers=auth_header(tokens[Role.ANALYST]),
        json={"name": "recolectar", "idempotency_key": "k1"},
    )
    assert duplicate.json()["task_id"] == task.json()["task_id"]

    listing = client.get(
        f"/api/v1/missions/{mission_id}/tasks",
        headers=auth_header(tokens[Role.VIEWER]),
    )
    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    audit = client.get(
        f"/api/v1/missions/{mission_id}/audit",
        headers=auth_header(tokens[Role.ANALYST]),
    )
    assert audit.status_code == 200
    assert any(event["action"] == "TASK_SCHEDULED" for event in audit.json()["events"])


def test_invalid_transition_returns_409(client, tokens) -> None:
    mission = _create_mission(client, tokens)
    response = client.post(
        f"/api/v1/missions/{mission['mission_id']}/transition",
        headers=auth_header(tokens[Role.ANALYST]),
        json={"target": "COMPLETED", "reason": "salto inválido"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


def test_sources_evaluation_detects_republication(client, tokens) -> None:
    payload = {
        "sources": [
            {
                "source_id": "primary",
                "name": "Fuente primaria",
                "category": "OSINT",
                "reliability": "B",
                "independence_key": "original",
                "last_validated_at": NOW.isoformat(),
                "terms_of_use": "Uso autorizado",
            },
            {
                "source_id": "replica",
                "name": "Réplica",
                "category": "OSINT",
                "reliability": "C",
                "independence_key": "copy",
                "last_validated_at": NOW.isoformat(),
                "terms_of_use": "Uso autorizado",
            },
        ],
        "reports": [
            {
                "report_id": "r-1",
                "source_id": "primary",
                "canonical_content_hash": "a" * 16,
                "published_at": NOW.isoformat(),
            },
            {
                "report_id": "r-2",
                "source_id": "replica",
                "canonical_content_hash": "a" * 16,
                "published_at": NOW.isoformat(),
            },
        ],
    }
    response = client.post(
        "/api/v1/sources/evaluate",
        headers=auth_header(tokens[Role.ANALYST]),
        json=payload,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["independence"]["independent_count"] == 1
    assert body["independence"]["duplicate_references"] == 1
    assert body["sources"]


def test_fusion_correlation_never_assigns_confidence(client, tokens) -> None:
    response = client.post(
        "/api/v1/fusion/correlate",
        headers=auth_header(tokens[Role.ANALYST]),
        json={
            "observations": [
                {
                    "observation_id": "o-1",
                    "discipline": "SOCMINT",
                    "observed_at": NOW.isoformat(),
                    "entity_id": "ent-1",
                    "evidence_ids": ["ev-1"],
                },
                {
                    "observation_id": "o-2",
                    "discipline": "SIGINT",
                    "observed_at": (NOW + timedelta(seconds=30)).isoformat(),
                    "entity_id": "ent-1",
                    "evidence_ids": ["ev-2"],
                },
            ],
            "window_seconds": 300,
            "max_distance_m": 500,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] == 1
    assert body["candidates"][0]["confidence"] is None
    assert body["candidates"][0]["requires_human_review"] is True


def test_sigint_rejects_unknown_sensor_and_private_content(client, tokens, gateway) -> None:
    sensor = synthetic_sensor(now=NOW)
    gateway.sensors.register(sensor)
    unknown = client.post(
        "/api/v1/sigint/events",
        headers=auth_header(tokens[Role.ANALYST]),
        json={
            "sensor_id": "SEN-UNKNOWN",
            "observable_type": "IMSI",
            "value": "310150123456789",
            "mission_id": "m-synthetic",
            "purpose": "Prueba de autorización de sensor",
        },
    )
    assert unknown.status_code == 403
    assert unknown.json()["error"]["code"] == "FORBIDDEN"

    forbidden = client.post(
        "/api/v1/sigint/events",
        headers=auth_header(tokens[Role.ANALYST]),
        json={
            "sensor_id": sensor.sensor_id,
            "observable_type": "RF_EVENT",
            "value": "burst-1",
            "mission_id": "m-synthetic",
            "purpose": "Prueba de contenido privado",
            "metadata": {"sms_body": "no permitido"},
        },
    )
    assert forbidden.status_code == 422

    accepted = client.post(
        "/api/v1/sigint/events",
        headers=auth_header(tokens[Role.ANALYST]),
        json={
            "sensor_id": sensor.sensor_id,
            "observable_type": "MSISDN",
            "value": "+34600111222",
            "mission_id": "m-synthetic",
            "purpose": "Validar enmascarado de selectores",
        },
    )
    assert accepted.status_code == 201, accepted.text
    body = accepted.json()
    assert body["token"].startswith("p1_")
    assert "+34600111222" not in str(body)


def test_rag_answer_filters_by_clearance(client, tokens, gateway) -> None:
    gateway.rag_index.add_chunk(
        DocumentChunk(
            chunk_id="c-green",
            text="ACME tiene una oficina pública en Madrid.",
            evidence_id="ev-green",
            mission_id="m-rag",
            tlp=TLP.GREEN,
            timestamp=NOW,
        )
    )
    gateway.rag_index.add_chunk(
        DocumentChunk(
            chunk_id="c-amber",
            text="ACME opera un dominio interno confidencial.",
            evidence_id="ev-amber",
            mission_id="m-rag",
            tlp=TLP.AMBER,
            timestamp=NOW,
        )
    )
    viewer = client.post(
        "/api/v1/rag/answer",
        headers=auth_header(tokens[Role.VIEWER]),
        json={"query": "oficina pública Madrid", "mission_id": "m-rag"},
    )
    assert viewer.status_code == 200
    assert "ev-amber" not in viewer.json()["citations"]

    analyst = client.post(
        "/api/v1/rag/answer",
        headers=auth_header(tokens[Role.ANALYST]),
        json={"query": "dominio interno confidencial", "mission_id": "m-rag"},
    )
    assert analyst.status_code == 200
    assert "ev-amber" in analyst.json()["citations"]


def test_rag_without_evidence_abstains(client, tokens) -> None:
    response = client.post(
        "/api/v1/rag/answer",
        headers=auth_header(tokens[Role.VIEWER]),
        json={"query": "consulta sin evidencia", "mission_id": "m-empty"},
    )
    assert response.status_code == 200
    assert response.json()["abstained"] is True
    assert response.json()["citations"] == []


def test_report_generation_and_fact_without_evidence(client, tokens) -> None:
    base = {
        "title": "Informe API",
        "mission_id": "m-1",
        "executive_summary": "Resumen ejecutivo con evidencia.",
        "scope": "Alcance de la misión.",
        "methodology": "Metodología documentada.",
        "key_judgments": [
            {
                "text": "ACME operó la infraestructura",
                "assertion_type": "FACT",
                "evidence_ids": ["ev-1"],
            }
        ],
        "evidence": [
            {
                "evidence_id": "ev-1",
                "sha256": "a" * 64,
                "tlp": "TLP:GREEN",
            }
        ],
        "tlp": "TLP:GREEN",
    }
    response = client.post(
        "/api/v1/reports/generate",
        headers=auth_header(tokens[Role.ANALYST]),
        json=base,
    )
    assert response.status_code == 201, response.text
    assert "## Key Judgments" in response.json()["markdown"]

    invalid = dict(base)
    invalid["key_judgments"] = [
        {"text": "Hecho sin evidencia", "assertion_type": "FACT"}
    ]
    rejected = client.post(
        "/api/v1/reports/generate",
        headers=auth_header(tokens[Role.ANALYST]),
        json=invalid,
    )
    assert rejected.status_code == 422


def test_agents_listing_is_admin_only(client, tokens) -> None:
    assert (
        client.get(
            "/api/v1/agents", headers=auth_header(tokens[Role.VIEWER])
        ).status_code
        == 403
    )
    response = client.get("/api/v1/agents", headers=auth_header(tokens[Role.ADMIN]))
    assert response.status_code == 200
    assert response.json()["count"] == 12


def test_evidence_vault_append_list_and_manifest(client, tokens) -> None:
    content = base64.b64encode(b"evidencia original").decode("ascii")
    append = client.post(
        "/api/v1/evidence/vault",
        headers=auth_header(tokens[Role.ANALYST]),
        json={
            "mission_id": "m-vault",
            "kind": "ORIGINAL",
            "source_id": "src-1",
            "tlp": "TLP:AMBER",
            "mime_type": "text/plain",
            "content_base64": content,
            "metadata": {"filename": "informe.txt"},
        },
    )
    assert append.status_code == 201, append.text
    evidence_id = append.json()["evidence_id"]

    listing = client.get(
        "/api/v1/evidence/vault",
        headers=auth_header(tokens[Role.VIEWER]),
        params={"mission_id": "m-vault"},
    )
    assert listing.status_code == 200
    assert listing.json()["count"] == 1
    assert listing.json()["chain"]["valid"] is True

    manifest = client.post(
        "/api/v1/evidence/manifests",
        headers=auth_header(tokens[Role.ANALYST]),
        json={
            "mission_id": "m-vault",
            "evidence_ids": [evidence_id],
            "model_versions": {"extractor": "v1"},
        },
    )
    assert manifest.status_code == 201, manifest.text
    body = manifest.json()
    assert body["signature"]
    assert body["manifest"]["entries"][0]["evidence_id"] == evidence_id
