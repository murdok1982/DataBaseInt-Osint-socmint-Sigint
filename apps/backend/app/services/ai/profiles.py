"""Perfiles de agentes especializados y su allowlist de herramientas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


class AgentProfileError(ValueError):
    """Perfil inválido o herramienta no autorizada."""


@dataclass(frozen=True)
class AgentProfile:
    """Identidad, permisos y presupuesto de un agente."""

    agent_id: str
    name: str
    role: str
    description: str
    model: str = "local-model"
    prompt_version: str = "v1"
    allowed_tools: tuple[str, ...] = ()
    max_tokens: int = 2048
    timeout_s: float = 30.0
    rate_limit_per_min: int = 30
    budget_tokens_per_run: int = 12000
    can_write_graph: bool = False

    def __post_init__(self) -> None:
        if not (self.agent_id or "").strip():
            raise AgentProfileError("agent_id es obligatorio.")
        if not (self.role or "").strip():
            raise AgentProfileError("role es obligatorio.")
        if self.can_write_graph:
            raise AgentProfileError(
                "Ningún agente LLM escribe el grafo validado; solo ATENEA aplica "
                "propuestas aprobadas fuera del LLM."
            )
        if int(self.rate_limit_per_min) < 1:
            raise AgentProfileError("rate_limit_per_min debe ser >= 1.")
        if int(self.budget_tokens_per_run) < int(self.max_tokens):
            raise AgentProfileError("El presupuesto debe cubrir al menos una llamada.")

    def allows(self, tool_name: str) -> bool:
        return tool_name in self.allowed_tools

    def to_dict(self) -> dict[str, object]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "role": self.role,
            "description": self.description,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "allowed_tools": list(self.allowed_tools),
            "max_tokens": self.max_tokens,
            "timeout_s": self.timeout_s,
            "rate_limit_per_min": self.rate_limit_per_min,
            "budget_tokens_per_run": self.budget_tokens_per_run,
            "can_write_graph": False,
        }


_READ_ONLY_TOOLS = (
    "search_graph",
    "get_evidence",
    "list_sources",
    "query_timeline",
    "get_mission",
)
_ANALYST_TOOLS = _READ_ONLY_TOOLS + ("create_annotation", "propose_entity")
_INGEST_TOOLS = _READ_ONLY_TOOLS + ("read_document", "extract_entities", "propose_relationship")


def default_profiles(model: str = "local-model") -> tuple[AgentProfile, ...]:
    """Los 12 perfiles exigidos por el prompt maestro."""
    return (
        AgentProfile(
            agent_id="mission_planner",
            name="Mission Planner",
            role="DIRECTOR_CELL",
            description="Descompone objetivos en PIR/EEI y tasking; no amplía alcance.",
            model=model,
            allowed_tools=("get_mission", "list_sources", "create_task_plan"),
        ),
        AgentProfile(
            agent_id="osint_analyst",
            name="OSINT Analyst",
            role="ARGOS",
            description="Analiza fuentes abiertas y registros públicos.",
            model=model,
            allowed_tools=_ANALYST_TOOLS,
        ),
        AgentProfile(
            agent_id="socmint_analyst",
            name="SOCMINT Analyst",
            role="ARACNE",
            description="Analiza fuentes sociales públicas y comunidades.",
            model=model,
            allowed_tools=_READ_ONLY_TOOLS + ("propose_entity",),
        ),
        AgentProfile(
            agent_id="document_analyst",
            name="Document Analyst",
            role="HERMES",
            description="Extrae entidades/relaciones con cita literal.",
            model=model,
            allowed_tools=_INGEST_TOOLS,
        ),
        AgentProfile(
            agent_id="entity_resolution_analyst",
            name="Entity Resolution Analyst",
            role="ATENEA",
            description="Propone resoluciones explicables; nunca fusiona.",
            model=model,
            allowed_tools=_READ_ONLY_TOOLS + ("propose_entity_merge",),
        ),
        AgentProfile(
            agent_id="graph_analyst",
            name="Graph Analyst",
            role="ATENEA",
            description="Explora vecindades y detecta alias/evasión.",
            model=model,
            allowed_tools=_READ_ONLY_TOOLS + ("subgraph", "alias_evasion"),
        ),
        AgentProfile(
            agent_id="temporal_analyst",
            name="Temporal Analyst",
            role="ATENEA",
            description="Analiza ventanas temporales y validez bitemporal.",
            model=model,
            allowed_tools=_READ_ONLY_TOOLS + ("query_timeline",),
        ),
        AgentProfile(
            agent_id="geoint_analyst",
            name="GEOINT Analyst",
            role="ATENEA",
            description="Correlaciona áreas de precisión, nunca puntos exactos.",
            model=model,
            allowed_tools=_READ_ONLY_TOOLS + ("query_geoint",),
        ),
        AgentProfile(
            agent_id="cti_analyst",
            name="CTI Analyst",
            role="ARGOS",
            description="Analiza infraestructura, dominios y certificados.",
            model=model,
            allowed_tools=_READ_ONLY_TOOLS + ("query_infrastructure",),
        ),
        AgentProfile(
            agent_id="evidence_auditor",
            name="Evidence Auditor",
            role="ATENEA",
            description="Verifica hashes, cadena de custodia y manifiestos.",
            model=model,
            allowed_tools=("get_evidence", "verify_evidence", "list_manifests"),
        ),
        AgentProfile(
            agent_id="fusion_analyst",
            name="Intelligence Fusion Analyst",
            role="ATENEA",
            description="Propone fusiones multi-INT con contradicciones.",
            model=model,
            allowed_tools=_READ_ONLY_TOOLS + ("propose_fusion",),
        ),
        AgentProfile(
            agent_id="report_generator",
            name="Report Generator",
            role="ATENEA",
            description="Genera informes reproducibles con citas verificables.",
            model=model,
            allowed_tools=("get_evidence", "build_report", "verify_citations"),
        ),
    )


class ProfileRegistry:
    """Registro de perfiles con validación de unicidad."""

    def __init__(self, profiles: Iterable[AgentProfile] | None = None) -> None:
        self._profiles: dict[str, AgentProfile] = {}
        for profile in profiles or default_profiles():
            self.register(profile)

    def register(self, profile: AgentProfile) -> AgentProfile:
        if profile.agent_id in self._profiles:
            raise AgentProfileError(f"Perfil duplicado: {profile.agent_id}")
        self._profiles[profile.agent_id] = profile
        return profile

    def get(self, agent_id: str) -> AgentProfile:
        profile = self._profiles.get(agent_id)
        if profile is None:
            raise AgentProfileError(f"Perfil desconocido: {agent_id}")
        return profile

    def list(self) -> list[AgentProfile]:
        return [self._profiles[key] for key in sorted(self._profiles)]

    def __len__(self) -> int:
        return len(self._profiles)


__all__ = [
    "AgentProfile",
    "AgentProfileError",
    "ProfileRegistry",
    "default_profiles",
]
