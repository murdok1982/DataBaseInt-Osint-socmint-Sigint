"""Rutas v3.2 — misiones, fuentes, fusión, SIGINT, RAG, informes y evidencia.

Zona: Agente 3 (``apps/backend/app/api/**``). Cambios **aditivos** sobre el
contrato v3.1; el sello v3.2.0 es provisional y exige ratificación humana.
"""

from __future__ import annotations

import base64
import binascii
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.api.v32_gateway import V32Gateway, get_v32_gateway
from app.core.errors import CODE_CONFLICT, CODE_NOT_FOUND, CODE_SERVICE_UNAVAILABLE, detail_from_code
from app.core.rbac import Role, require_role
from app.core.users import Principal
from app.services.fusion.correlation import Discipline, GeoPoint, Observation
from app.services.governance.tlp import TLP, clearance_for_role
from app.services.missions.orchestrator import OrchestratorError
from app.services.missions.state_machine import InvalidTransition, MissionState
from app.services.reporting.builder import (
    AssertionType,
    EvidenceManifestEntry,
    KeyJudgment,
    ReportInput,
    ReportValidationError,
    SourceManifestEntry,
)
from app.services.sigint.models import (
    ObservableType,
    SensorNotAuthorized,
    SigintPolicyViolation,
)
from app.services.sources.registry import SourceCategory

router = APIRouter()
MAX_EVIDENCE_BYTES = 5 * 1024 * 1024


# =====================================================================
# Schemas
# =====================================================================
class MissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=3, max_length=200)
    purpose: str = Field(min_length=10, max_length=2000)
    legal_basis: str = Field(min_length=5, max_length=2000)
    tlp: TLP = TLP.AMBER
    priority: int = Field(default=3, ge=1, le=5)
    pir: list[str] = Field(default_factory=list)
    eei: list[str] = Field(default_factory=list)


class MissionTransitionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: MissionState
    reason: str = Field(min_length=5, max_length=1000)


class MissionTaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=200)
    payload: dict[str, Any] = Field(default_factory=dict)
    priority: int = Field(default=3, ge=1, le=5)
    max_attempts: int = Field(default=3, ge=1, le=10)
    timeout_s: float = Field(default=60.0, gt=0, le=3600)
    idempotency_key: Optional[str] = Field(default=None, max_length=200)


class SourceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    category: SourceCategory
    reliability: str = Field(pattern=r"^[A-Fa-f]$")
    independence_key: str = Field(min_length=1, max_length=200)
    last_validated_at: datetime
    terms_of_use: str = Field(min_length=1, max_length=2000)
    acquisition_method: str = Field(default="manual", max_length=100)
    expected_freshness_days: int = Field(default=30, ge=1, le=3650)
    coverage: float = Field(default=0.5, ge=0, le=1)
    bias: float = Field(default=0.0, ge=0, le=1)
    available: bool = True
    owner_known: bool = False
    url: str = Field(default="", max_length=2000)


class ReportReferenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    report_id: str = Field(min_length=1, max_length=100)
    source_id: str = Field(min_length=1, max_length=100)
    canonical_content_hash: str = Field(min_length=8, max_length=128)
    published_at: datetime
    primary_source_id: str = Field(default="", max_length=100)
    url: str = Field(default="", max_length=2000)


class SourceEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sources: list[SourceIn] = Field(min_length=1, max_length=200)
    reports: list[ReportReferenceIn] = Field(default_factory=list, max_length=2000)
    now: Optional[datetime] = None


class PointIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class ObservationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observation_id: str = Field(min_length=1, max_length=100)
    discipline: Discipline
    observed_at: datetime
    entity_id: str = Field(default="", max_length=100)
    selectors: list[str] = Field(default_factory=list, max_length=50)
    point: Optional[PointIn] = None
    precision_m: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    tlp: TLP = TLP.AMBER
    evidence_ids: list[str] = Field(default_factory=list, max_length=100)
    attributes: dict[str, Any] = Field(default_factory=dict)
    summary: str = Field(default="", max_length=1000)


class CorrelationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observations: list[ObservationIn] = Field(min_length=2, max_length=200)
    window_seconds: float = Field(default=300, ge=0, le=2_592_000)
    max_distance_m: float = Field(default=500, ge=0, le=1_000_000)
    min_disciplines: int = Field(default=2, ge=2, le=5)
    limit: int = Field(default=100, ge=1, le=500)


class SigintEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sensor_id: str = Field(min_length=1, max_length=100)
    observable_type: ObservableType
    value: str = Field(min_length=1, max_length=500)
    mission_id: str = Field(min_length=1, max_length=100)
    purpose: str = Field(min_length=10, max_length=1000)
    observed_at: Optional[datetime] = None
    point: Optional[PointIn] = None
    precision_m: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    tlp: TLP = TLP.AMBER
    metadata: dict[str, Any] = Field(default_factory=dict)
    evidence_id: str = Field(default="", max_length=100)


class RagQueryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=3, max_length=2000)
    mission_id: str = Field(default="", max_length=100)
    as_of: Optional[datetime] = None
    top_k: int = Field(default=5, ge=1, le=50)
    embedding: Optional[list[float]] = Field(default=None, max_length=4096)
    metadata_filter: Optional[dict[str, Any]] = None


class KeyJudgmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=2000)
    assertion_type: AssertionType
    evidence_ids: list[str] = Field(default_factory=list)
    confidence_note: str = Field(default="", max_length=500)


class EvidenceEntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_id: str = Field(min_length=1, max_length=100)
    sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    tlp: TLP = TLP.AMBER
    kind: str = Field(default="ORIGINAL", max_length=50)


class SourceEntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    reliability: str = Field(default="C", pattern=r"^[A-Fa-f]$")
    independence_key: str = Field(default="", max_length=200)


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=300)
    mission_id: str = Field(min_length=1, max_length=100)
    executive_summary: str = Field(min_length=10, max_length=10000)
    scope: str = Field(min_length=5, max_length=5000)
    methodology: str = Field(min_length=5, max_length=5000)
    key_judgments: list[KeyJudgmentIn] = Field(default_factory=list, max_length=200)
    findings: list[str] = Field(default_factory=list, max_length=200)
    relationships: list[str] = Field(default_factory=list, max_length=200)
    contradictions: list[str] = Field(default_factory=list, max_length=200)
    alternative_hypotheses: list[str] = Field(default_factory=list, max_length=200)
    limitations: list[str] = Field(default_factory=list, max_length=200)
    intelligence_gaps: list[str] = Field(default_factory=list, max_length=200)
    recommendations: list[str] = Field(default_factory=list, max_length=200)
    evidence: list[EvidenceEntryIn] = Field(default_factory=list, max_length=1000)
    sources: list[SourceEntryIn] = Field(default_factory=list, max_length=500)
    model_versions: dict[str, str] = Field(default_factory=dict)
    tlp: TLP = TLP.AMBER
    generated_at: Optional[datetime] = None


class EvidenceAppendIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mission_id: str = Field(min_length=1, max_length=100)
    kind: str = Field(default="ORIGINAL", max_length=50)
    source_id: str = Field(default="", max_length=100)
    tlp: TLP = TLP.AMBER
    mime_type: str = Field(default="application/octet-stream", max_length=200)
    content_base64: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    supporting_evidence_ids: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("content_base64")
    @classmethod
    def _b64_size(cls, value: str) -> str:
        if len(value) > MAX_EVIDENCE_BYTES * 2:
            raise ValueError("El contenido codificado supera el límite.")
        return value


class ManifestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mission_id: str = Field(min_length=1, max_length=100)
    evidence_ids: list[str] = Field(min_length=1, max_length=1000)
    model_versions: dict[str, str] = Field(default_factory=dict)


# =====================================================================
# Misiones
# =====================================================================
@router.post(
    "/missions",
    operation_id="createMission",
    status_code=status.HTTP_201_CREATED,
    tags=["missions"],
)
def create_mission(
    body: MissionCreate,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    mission = gateway.missions.create_mission(
        name=body.name,
        purpose=body.purpose,
        legal_basis=body.legal_basis,
        created_by=user.id,
        tlp=body.tlp,
        priority=body.priority,
        pir=body.pir,
        eei=body.eei,
    )
    return mission.to_dict()


@router.get("/missions", operation_id="listMissions", tags=["missions"])
def list_missions(
    state: Optional[MissionState] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    user: Principal = Depends(require_role(Role.VIEWER)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    missions = [
        mission.to_dict()
        for mission in gateway.missions.missions.values()
        if state is None or mission.state is state
    ][:limit]
    return {"missions": missions, "count": len(missions)}


@router.get("/missions/{mission_id}", operation_id="getMission", tags=["missions"])
def get_mission(
    mission_id: str,
    user: Principal = Depends(require_role(Role.VIEWER)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        return gateway.missions.get_mission(mission_id).to_dict()
    except OrchestratorError as exc:
        raise _not_found(str(exc)) from exc


@router.post(
    "/missions/{mission_id}/transition",
    operation_id="transitionMission",
    tags=["missions"],
)
def transition_mission(
    mission_id: str,
    body: MissionTransitionIn,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        mission = gateway.missions.transition(
            mission_id, body.target, actor=user.id, reason=body.reason
        )
    except OrchestratorError as exc:
        raise _not_found(str(exc)) from exc
    except InvalidTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail_from_code(CODE_CONFLICT, str(exc)),
        ) from exc
    return mission.to_dict()


@router.post(
    "/missions/{mission_id}/tasks",
    operation_id="scheduleMissionTask",
    status_code=status.HTTP_201_CREATED,
    tags=["missions"],
)
def schedule_mission_task(
    mission_id: str,
    body: MissionTaskCreate,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        task = gateway.missions.add_task(
            mission_id,
            name=body.name,
            payload=body.payload,
            priority=body.priority,
            max_attempts=body.max_attempts,
            timeout_s=body.timeout_s,
            idempotency_key=body.idempotency_key,
        )
    except OrchestratorError as exc:
        message = str(exc)
        if "desconocida" in message:
            raise _not_found(message) from exc
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail_from_code(CODE_CONFLICT, message),
        ) from exc
    return task.to_dict()


@router.get(
    "/missions/{mission_id}/tasks",
    operation_id="listMissionTasks",
    tags=["missions"],
)
def list_mission_tasks(
    mission_id: str,
    user: Principal = Depends(require_role(Role.VIEWER)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        gateway.missions.get_mission(mission_id)
    except OrchestratorError as exc:
        raise _not_found(str(exc)) from exc
    tasks = gateway.mission_tasks(mission_id)
    return {"tasks": tasks, "count": len(tasks)}


@router.get(
    "/missions/{mission_id}/audit",
    operation_id="listMissionAudit",
    tags=["missions"],
)
def list_mission_audit(
    mission_id: str,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        gateway.missions.get_mission(mission_id)
    except OrchestratorError as exc:
        raise _not_found(str(exc)) from exc
    events = gateway.mission_audit(mission_id)
    return {"events": events, "count": len(events)}


# =====================================================================
# Fuentes
# =====================================================================
@router.post(
    "/sources/evaluate",
    operation_id="evaluateSources",
    tags=["sources"],
)
def evaluate_sources(
    body: SourceEvaluationRequest,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        return gateway.evaluate_sources(
            [source.model_dump() for source in body.sources],
            [report.model_dump() for report in body.reports],
            now=body.now,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail_from_code("VALIDATION_ERROR", str(exc)),
        ) from exc


@router.get("/sources", operation_id="listSources", tags=["sources"])
def list_sources(
    available: Optional[bool] = Query(default=None),
    user: Principal = Depends(require_role(Role.VIEWER)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    sources = [source.to_dict() for source in gateway.sources.list(available=available)]
    return {"sources": sources, "count": len(sources)}


# =====================================================================
# Fusión multi-INT
# =====================================================================
@router.post(
    "/fusion/correlate",
    operation_id="correlateObservations",
    tags=["fusion"],
)
def correlate_observations(
    body: CorrelationRequest,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    observations = [
        Observation(
            observation_id=item.observation_id,
            discipline=item.discipline,
            observed_at=item.observed_at,
            entity_id=item.entity_id,
            selectors=tuple(item.selectors),
            point=GeoPoint(item.point.lat, item.point.lon) if item.point else None,
            precision_m=item.precision_m,
            tlp=item.tlp,
            evidence_ids=tuple(item.evidence_ids),
            attributes=item.attributes,
            summary=item.summary,
        )
        for item in body.observations
    ]
    candidates = gateway.correlate(
        observations,
        window_seconds=body.window_seconds,
        max_distance_m=body.max_distance_m,
        min_disciplines=body.min_disciplines,
        limit=body.limit,
    )
    return {
        "candidates": candidates,
        "count": len(candidates),
        "disclaimer": (
            "Los candidatos no son atribuciones de identidad ni causalidad; "
            "requieren revisión humana y confidence es null."
        ),
    }


# =====================================================================
# SIGINT restringido
# =====================================================================
@router.post(
    "/sigint/events",
    operation_id="ingestSigintEvent",
    status_code=status.HTTP_201_CREATED,
    tags=["sigint"],
)
def ingest_sigint_event(
    body: SigintEventIn,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        event = gateway.normalizer.normalize(
            sensor_id=body.sensor_id,
            observable_type=body.observable_type,
            value=body.value,
            mission_id=body.mission_id,
            purpose=body.purpose,
            observed_at=body.observed_at,
            point=GeoPoint(body.point.lat, body.point.lon) if body.point else None,
            precision_m=body.precision_m,
            tlp=body.tlp,
            metadata=body.metadata,
            evidence_id=body.evidence_id,
        )
    except SensorNotAuthorized as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail_from_code("FORBIDDEN", str(exc)),
        ) from exc
    except (SigintPolicyViolation, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail_from_code("VALIDATION_ERROR", str(exc)),
        ) from exc
    return event.to_dict()


@router.get("/sigint/sensors", operation_id="listSigintSensors", tags=["sigint"])
def list_sigint_sensors(
    user: Principal = Depends(require_role(Role.VIEWER)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    sensors = [sensor.to_dict() for sensor in gateway.sensors.list()]
    return {"sensors": sensors, "count": len(sensors)}


# =====================================================================
# RAG
# =====================================================================
@router.post("/rag/answer", operation_id="answerRag", tags=["rag"])
def answer_rag(
    body: RagQueryIn,
    user: Principal = Depends(require_role(Role.VIEWER)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    return gateway.answer_rag(
        body.query,
        mission_id=body.mission_id,
        clearance=clearance_for_role(user.role.value),
        as_of=body.as_of,
        embedding=body.embedding,
        metadata_filter=body.metadata_filter,
        top_k=body.top_k,
    )


# =====================================================================
# Informes
# =====================================================================
@router.post(
    "/reports/generate",
    operation_id="generateReport",
    status_code=status.HTTP_201_CREATED,
    tags=["reports"],
)
def generate_report(
    body: ReportRequest,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        report_input = ReportInput(
            title=body.title,
            mission_id=body.mission_id,
            created_by=user.id,
            executive_summary=body.executive_summary,
            scope=body.scope,
            methodology=body.methodology,
            key_judgments=tuple(
                KeyJudgment(
                    text=item.text,
                    assertion_type=item.assertion_type,
                    evidence_ids=tuple(item.evidence_ids),
                    confidence_note=item.confidence_note,
                )
                for item in body.key_judgments
            ),
            findings=tuple(body.findings),
            relationships=tuple(body.relationships),
            contradictions=tuple(body.contradictions),
            alternative_hypotheses=tuple(body.alternative_hypotheses),
            limitations=tuple(body.limitations),
            intelligence_gaps=tuple(body.intelligence_gaps),
            recommendations=tuple(body.recommendations),
            evidence=tuple(
                EvidenceManifestEntry(
                    evidence_id=item.evidence_id,
                    sha256=item.sha256.lower(),
                    tlp=item.tlp,
                    kind=item.kind,
                )
                for item in body.evidence
            ),
            sources=tuple(
                SourceManifestEntry(
                    source_id=item.source_id,
                    name=item.name,
                    reliability=item.reliability.upper(),
                    independence_key=item.independence_key,
                )
                for item in body.sources
            ),
            model_versions=body.model_versions,
            tlp=body.tlp,
            generated_at=body.generated_at,
        )
        report = gateway.reports.build(report_input)
    except (ReportValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail_from_code("VALIDATION_ERROR", str(exc)),
        ) from exc
    return {"report": report.to_dict(), "markdown": report.markdown()}


# =====================================================================
# Agentes
# =====================================================================
@router.get("/agents", operation_id="listAgentProfiles", tags=["agents"])
def list_agent_profiles(
    user: Principal = Depends(require_role(Role.ADMIN)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    profiles = [profile.to_dict() for profile in gateway.profiles.list()]
    return {"agents": profiles, "count": len(profiles)}


# =====================================================================
# Evidence Vault
# =====================================================================
@router.post(
    "/evidence/vault",
    operation_id="appendEvidence",
    status_code=status.HTTP_201_CREATED,
    tags=["evidence"],
)
def append_evidence(
    body: EvidenceAppendIn,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        content = base64.b64decode(body.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail_from_code("VALIDATION_ERROR", "content_base64 inválido."),
        ) from exc
    if len(content) > MAX_EVIDENCE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=detail_from_code("PAYLOAD_TOO_LARGE", "La evidencia supera 5 MB."),
        )
    try:
        record = gateway.append_evidence(
            content=content,
            kind=body.kind,
            mission_id=body.mission_id,
            source_id=body.source_id,
            tlp=body.tlp,
            mime_type=body.mime_type,
            metadata=body.metadata,
            supporting_evidence_ids=body.supporting_evidence_ids,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail_from_code("VALIDATION_ERROR", str(exc)),
        ) from exc
    return record


@router.get("/evidence/vault", operation_id="listVaultEvidence", tags=["evidence"])
def list_vault_evidence(
    mission_id: str = Query(default="", max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    user: Principal = Depends(require_role(Role.VIEWER)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    return gateway.list_evidence(mission_id=mission_id, limit=limit)


@router.post(
    "/evidence/manifests",
    operation_id="createEvidenceManifest",
    status_code=status.HTTP_201_CREATED,
    tags=["evidence"],
)
def create_evidence_manifest(
    body: ManifestRequest,
    user: Principal = Depends(require_role(Role.ANALYST)),
    gateway: V32Gateway = Depends(get_v32_gateway),
) -> dict[str, Any]:
    try:
        return gateway.create_manifest(
            mission_id=body.mission_id,
            evidence_ids=body.evidence_ids,
            signer=user.id,
            model_versions=body.model_versions,
        )
    except KeyError as exc:
        raise _not_found(str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail_from_code(CODE_SERVICE_UNAVAILABLE, str(exc)),
        ) from exc


def _not_found(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=detail_from_code(CODE_NOT_FOUND, message),
    )


__all__ = ["router"]
