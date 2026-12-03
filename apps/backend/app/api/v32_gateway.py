"""Gateway de los servicios v3.2 (API aditiva).

Mantiene una instancia en proceso de los servicios que aún no tienen adaptador
PostgreSQL en la API. Está diseñado para inyectarse/sustituirse en tests y para
migrar a repositorios persistentes sin cambiar las rutas.
"""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from typing import Any, Iterable, Mapping, Optional

from app.services.ai.profiles import ProfileRegistry
from app.services.evidence_vault.chain import EvidenceVault
from app.services.evidence_vault.manifest import build_manifest, sign_manifest
from app.services.evidence_vault.models import EvidenceKind
from app.services.evidence_vault.store import MemoryVaultStore
from app.services.fusion.correlation import Observation, correlate
from app.services.governance.tlp import TLP
from app.services.missions.orchestrator import MissionOrchestrator
from app.services.rag.answer import RagEngine
from app.services.rag.index import InMemoryIndex
from app.services.reporting.builder import ReportBuilder
from app.services.sigint.normalizer import SigintNormalizer
from app.services.sigint.registry import SensorRegistry
from app.services.sources.independence import ReportReference, compute_independence
from app.services.sources.quality import evaluate_source
from app.services.sources.registry import SourceCategory, SourceProfile, SourceRegistry


class V32Gateway:
    """Servicios v3.2 en proceso; sin acceso directo a la base desde la API."""

    def __init__(self, *, sigint_key: Optional[str] = None) -> None:
        self.missions = MissionOrchestrator()
        self.sources = SourceRegistry()
        self.vault = EvidenceVault(MemoryVaultStore())
        self.sensors = SensorRegistry()
        self.rag_index = InMemoryIndex()
        self.profiles = ProfileRegistry()
        self.reports = ReportBuilder()
        self._sigint_key = sigint_key or os.environ.get("SIGINT_PSEUDONYM_KEY") or secrets.token_urlsafe(32)

    @property
    def normalizer(self) -> SigintNormalizer:
        return SigintNormalizer(self.sensors, self._sigint_key)

    def vault_signing_key(self) -> str:
        key = os.environ.get("VAULT_SIGNING_KEY", "").strip()
        if len(key) < 16:
            raise RuntimeError(
                "VAULT_SIGNING_KEY no está configurada (mínimo 16 bytes)."
            )
        return key

    # --- misiones ----------------------------------------------------
    def mission_payloads(self) -> list[dict[str, Any]]:
        return [mission.to_dict() for mission in self.missions.missions.values()]

    def mission_tasks(self, mission_id: str) -> list[dict[str, Any]]:
        return [
            task.to_dict()
            for task in self.missions.scheduler.tasks()
            if task.mission_id == mission_id
        ]

    def mission_audit(self, mission_id: str) -> list[dict[str, Any]]:
        return [
            event
            for event in self.missions.audit_log
            if event.get("mission_id") == mission_id
        ]

    # --- fuentes -----------------------------------------------------
    def evaluate_sources(
        self,
        sources: Iterable[Mapping[str, Any]],
        reports: Iterable[Mapping[str, Any]],
        *,
        now: Optional[Any] = None,
    ) -> dict[str, Any]:
        for payload in sources:
            source_id = str(payload["source_id"])
            if self.sources.get(source_id) is None:
                self.sources.add(
                    SourceProfile(
                        source_id=source_id,
                        name=str(payload["name"]),
                        category=(
                            payload["category"]
                            if isinstance(payload["category"], SourceCategory)
                            else SourceCategory(str(payload["category"]))
                        ),
                        reliability=str(payload["reliability"]),
                        independence_key=str(payload["independence_key"]),
                        last_validated_at=payload["last_validated_at"],
                        terms_of_use=str(payload["terms_of_use"]),
                        acquisition_method=str(payload.get("acquisition_method") or "manual"),
                        expected_freshness_days=int(payload.get("expected_freshness_days") or 30),
                        coverage=float(payload.get("coverage", 0.5)),
                        bias=float(payload.get("bias", 0.0)),
                        available=bool(payload.get("available", True)),
                        owner_known=bool(payload.get("owner_known", False)),
                        url=str(payload.get("url") or ""),
                    )
                )
        references = [
            ReportReference(
                report_id=str(item["report_id"]),
                source_id=str(item["source_id"]),
                canonical_content_hash=str(item["canonical_content_hash"]),
                published_at=item["published_at"],
                primary_source_id=str(item.get("primary_source_id") or ""),
                url=str(item.get("url") or ""),
            )
            for item in reports
        ]
        independence = compute_independence(references, self.sources)
        qualities = [
            evaluate_source(
                self.sources.require(source.source_id),
                now=now,
                republication_ratio=independence.republication_ratio,
            ).to_dict()
            for source in self.sources.list()
        ]
        return {
            "sources": qualities,
            "independence": independence.to_dict(),
            "disclaimer": (
                "Las republicaciones no cuentan como confirmaciones independientes."
            ),
        }

    # --- evidencia ---------------------------------------------------
    def append_evidence(
        self,
        *,
        content: bytes,
        kind: EvidenceKind | str,
        mission_id: str,
        source_id: str,
        tlp: TLP | str,
        mime_type: str,
        metadata: Mapping[str, Any],
        supporting_evidence_ids: Iterable[str] = (),
    ) -> dict[str, Any]:
        record = self.vault.append(
            content,
            kind=kind,
            mission_id=mission_id,
            source_id=source_id,
            tlp=tlp,
            mime_type=mime_type,
            metadata=dict(metadata),
            supporting_evidence_ids=supporting_evidence_ids,
        )
        return record.to_dict()

    def list_evidence(self, *, mission_id: str = "", limit: int = 100) -> dict[str, Any]:
        records = [
            record
            for record in self.vault.records()
            if not mission_id or record.mission_id == mission_id
        ][: max(0, limit)]
        return {
            "records": [record.to_dict() for record in records],
            "count": len(records),
            "chain": self.vault.verify(check_blobs=True).to_dict(),
        }

    def create_manifest(
        self,
        *,
        mission_id: str,
        evidence_ids: Iterable[str],
        signer: str,
        model_versions: Mapping[str, str],
    ) -> dict[str, Any]:
        wanted = list(evidence_ids)
        records = [self.vault.get(evidence_id) for evidence_id in wanted]
        missing = [evidence_id for evidence_id, record in zip(wanted, records) if record is None]
        if missing:
            raise KeyError(f"Evidencia no encontrada: {missing}")
        manifest = build_manifest(
            [record for record in records if record is not None],
            mission_id=mission_id or None,
            model_versions=dict(model_versions),
        )
        signed = sign_manifest(manifest, self.vault_signing_key(), signer=signer)
        return signed.to_dict()

    # --- fusión / RAG ------------------------------------------------
    def correlate(self, observations: Iterable[Observation], **kwargs: Any) -> list[dict[str, Any]]:
        candidates = correlate(observations, **kwargs)
        return [candidate.to_dict() for candidate in candidates]

    def answer_rag(self, query: str, **kwargs: Any) -> dict[str, Any]:
        engine = RagEngine(self.rag_index)
        return engine.answer(query, **kwargs).to_dict()


@lru_cache(maxsize=1)
def get_v32_gateway() -> V32Gateway:
    """Instancia inyectable; los tests pueden limpiar la caché."""
    return V32Gateway()


def reset_v32_gateway() -> None:
    get_v32_gateway.cache_clear()


__all__ = ["V32Gateway", "get_v32_gateway", "reset_v32_gateway"]
