"""Resolución de entidades explicable y con abstención."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable, Optional

from app.services.entity_resolution.signals import (
    STRONG_SELECTORS,
    EntitySnapshot,
    Signal,
    SignalType,
    normalize_name,
    selector_token,
)


class ResolutionDecision(str, Enum):
    NO_MATCH = "NO_MATCH"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    PROPOSE_MERGE = "PROPOSE_MERGE"


@dataclass(frozen=True)
class ResolutionProposal:
    """Propuesta de resolución; nunca es una fusión aplicada."""

    left_id: str
    right_id: str
    decision: ResolutionDecision
    score: float
    signals: tuple[Signal, ...]
    supporting_evidence_ids: tuple[str, ...]
    contradicting_evidence_ids: tuple[str, ...]
    uncertainty: float
    explanation: str
    requires_human_review: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "left_id": self.left_id,
            "right_id": self.right_id,
            "decision": self.decision.value,
            "score": round(self.score, 3),
            "signals": [signal.to_dict() for signal in self.signals],
            "supporting_evidence": list(self.supporting_evidence_ids),
            "contradicting_evidence": list(self.contradicting_evidence_ids),
            "uncertainty": round(self.uncertainty, 3),
            "explanation": self.explanation,
            "requires_human_review": self.requires_human_review,
        }

    @property
    def is_merge_applied(self) -> bool:
        """Una propuesta nunca aplica la fusión por sí sola."""
        return False


def _jaccard(left: Iterable[str], right: Iterable[str]) -> float:
    a, b = set(left), set(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _name_similarity(left: EntitySnapshot, right: EntitySnapshot) -> float:
    best = 0.0
    for left_name in left.names:
        for right_name in right.names:
            a = set(normalize_name(left_name).split())
            b = set(normalize_name(right_name).split())
            if not a or not b:
                continue
            best = max(best, len(a & b) / len(a | b))
    return best


def _strong_selector_signals(
    left: EntitySnapshot, right: EntitySnapshot
) -> list[Signal]:
    signals: list[Signal] = []
    evidence = tuple(sorted(set(left.evidence_ids) | set(right.evidence_ids)))
    for kind in sorted(STRONG_SELECTORS):
        left_values = {
            selector_token(kind, str(value))
            for value in left.selectors.get(kind, ())
            if str(value).strip()
        }
        right_values = {
            selector_token(kind, str(value))
            for value in right.selectors.get(kind, ())
            if str(value).strip()
        }
        if not left_values or not right_values:
            continue
        shared = left_values & right_values
        if shared:
            signals.append(
                Signal(
                    signal_type=SignalType.DETERMINISTIC,
                    name=f"strong_selector:{kind}",
                    weight=0.9,
                    matched=True,
                    rationale=f"Identificador {kind} coincide: {sorted(shared)[0]}",
                    evidence_ids=evidence,
                )
            )
        else:
            signals.append(
                Signal(
                    signal_type=SignalType.DETERMINISTIC,
                    name=f"strong_selector_conflict:{kind}",
                    weight=0.0,
                    matched=False,
                    contradiction=True,
                    rationale=(
                        f"Identificador {kind} presente en ambas entidades pero distinto; "
                        "impide proponer fusión."
                    ),
                    evidence_ids=evidence,
                )
            )
    return signals


def _weak_selector_signals(
    left: EntitySnapshot, right: EntitySnapshot
) -> list[Signal]:
    """Selectores compartidos que **no** identifican por sí solos (email, IP…)."""
    weights = {
        "email": 0.25,
        "domain": 0.2,
        "ip": 0.2,
        "ipv4": 0.2,
        "username": 0.2,
        "handle": 0.2,
        "mac_address": 0.2,
    }
    signals: list[Signal] = []
    evidence = tuple(sorted(set(left.evidence_ids) | set(right.evidence_ids)))
    for kind in sorted((set(left.selectors) | set(right.selectors)) - STRONG_SELECTORS):
        left_values = {
            selector_token(kind, str(value))
            for value in left.selectors.get(kind, ())
            if str(value).strip()
        }
        right_values = {
            selector_token(kind, str(value))
            for value in right.selectors.get(kind, ())
            if str(value).strip()
        }
        shared = left_values & right_values
        if not shared:
            continue
        weight = weights.get(kind.strip().lower().replace("-", "_"), 0.1)
        signals.append(
            Signal(
                signal_type=SignalType.PROBABILISTIC,
                name=f"shared_selector:{kind}",
                weight=weight,
                matched=True,
                rationale=(
                    f"Selector {kind} compartido ({sorted(shared)[0]}); "
                    "puede ser una cuenta/dispositivo compartido, no identidad."
                ),
                evidence_ids=evidence,
            )
        )
    return signals


def build_signals(left: EntitySnapshot, right: EntitySnapshot) -> tuple[Signal, ...]:
    """Construye el conjunto explicable de señales de un par."""
    signals: list[Signal] = _strong_selector_signals(left, right)
    signals.extend(_weak_selector_signals(left, right))
    evidence = tuple(sorted(set(left.evidence_ids) | set(right.evidence_ids)))

    shared_aliases = left.alias_set & right.alias_set
    if shared_aliases:
        signals.append(
            Signal(
                signal_type=SignalType.PROBABILISTIC,
                name="shared_alias",
                weight=0.15,
                matched=True,
                rationale=(
                    f"Alias compartido ({sorted(shared_aliases)[0]}); un alias no "
                    "confirma identidad."
                ),
                evidence_ids=evidence,
            )
        )

    similarity = _name_similarity(left, right)
    if similarity >= 0.6:
        signals.append(
            Signal(
                signal_type=SignalType.PROBABILISTIC,
                name="name_similarity",
                weight=min(0.4, 0.4 * similarity),
                matched=True,
                rationale=f"Similitud de nombre {similarity:.2f} (señal débil).",
                evidence_ids=evidence,
            )
        )

    if left.valid_from and right.valid_from:
        left_start = left.valid_from
        right_start = right.valid_from
        left_end = left.valid_until
        right_end = right.valid_until
        overlap = (left_end is None or right_end is None) or (left_start <= right_end and right_start <= left_end)
        if overlap:
            signals.append(
                Signal(
                    signal_type=SignalType.TEMPORAL,
                    name="validity_overlap",
                    weight=0.1,
                    matched=True,
                    rationale="Periodos de validez compatibles.",
                    evidence_ids=evidence,
                )
            )

    shared_context = {
        key
        for key in set(left.attributes) & set(right.attributes)
        if left.attributes[key] is not None
        and right.attributes[key] is not None
        and str(left.attributes[key]).strip().lower()
        == str(right.attributes[key]).strip().lower()
    }
    if shared_context:
        weight = min(0.25, 0.1 * len(shared_context))
        signals.append(
            Signal(
                signal_type=SignalType.CONTEXTUAL,
                name="shared_context",
                weight=weight,
                matched=True,
                rationale=f"Atributos contextuales compartidos: {sorted(shared_context)}.",
                evidence_ids=evidence,
            )
        )
    conflicting_context = {
        key
        for key in set(left.attributes) & set(right.attributes)
        if left.attributes[key] is not None
        and right.attributes[key] is not None
        and str(left.attributes[key]).strip().lower()
        != str(right.attributes[key]).strip().lower()
    }
    if conflicting_context:
        signals.append(
            Signal(
                signal_type=SignalType.CONTEXTUAL,
                name="conflicting_context",
                weight=0.0,
                matched=False,
                contradiction=True,
                rationale=(
                    f"Atributos incompatibles: {sorted(conflicting_context)}. "
                    "Se conserva la contradicción."
                ),
                evidence_ids=evidence,
            )
        )

    neighbor_similarity = _jaccard(left.neighbor_ids, right.neighbor_ids)
    if neighbor_similarity > 0:
        signals.append(
            Signal(
                signal_type=SignalType.GRAPH,
                name="shared_neighbors",
                weight=min(0.3, 0.3 * neighbor_similarity),
                matched=True,
                rationale=(
                    f"Vecindario compartido {neighbor_similarity:.2f}; puede reflejar "
                    "una entidad intermedia común."
                ),
                evidence_ids=evidence,
            )
        )
    return tuple(signals)


def _explain(
    decision: ResolutionDecision,
    active: list[Signal],
    contradictions: list[Signal],
) -> str:
    parts: list[str] = []
    if active:
        parts.append("Señales activas: " + ", ".join(signal.name for signal in active))
    if contradictions:
        parts.append(
            "Contradicciones: " + ", ".join(signal.name for signal in contradictions)
        )
    if decision is ResolutionDecision.NO_MATCH:
        parts.append("Sin señales suficientes; no se propone ninguna acción.")
    elif decision is ResolutionDecision.NEEDS_REVIEW:
        parts.append(
            "Las señales son débiles o contradictorias; se requiere revisión humana."
        )
    else:
        parts.append(
            "Propuesta de fusión con evidencia; no es una identidad confirmada."
        )
    return "; ".join(parts)


def resolve(
    left: EntitySnapshot,
    right: EntitySnapshot,
    *,
    min_score: float = 0.5,
) -> ResolutionProposal:
    """Resuelve un par de entidades y devuelve una propuesta explicable.

    Reglas duras:

    * sin señales activas → ``NO_MATCH``;
    * solo alias/nombre/contexto → ``NEEDS_REVIEW``;
    * cualquier contradicción → ``NEEDS_REVIEW``;
    * identificador fuerte sin contradicción → ``PROPOSE_MERGE`` (revisión humana).
    """
    if left.entity_id == right.entity_id:
        raise ValueError("No se resuelve una entidad consigo misma.")
    signals = build_signals(left, right)
    active = [
        signal for signal in signals if signal.matched and not signal.contradiction
    ]
    contradictions = [signal for signal in signals if signal.contradiction]
    supporting = tuple(
        sorted({evidence for signal in active for evidence in signal.evidence_ids})
    )
    contradicting = tuple(
        sorted(
            {evidence for signal in contradictions for evidence in signal.evidence_ids}
        )
    )
    score = min(1.0, sum(signal.weight for signal in active))
    has_deterministic = any(
        signal.signal_type is SignalType.DETERMINISTIC and signal.matched
        for signal in active
    )

    if contradictions:
        decision = ResolutionDecision.NEEDS_REVIEW
    elif not active:
        decision = ResolutionDecision.NO_MATCH
    elif has_deterministic and score >= min_score:
        decision = ResolutionDecision.PROPOSE_MERGE
    else:
        decision = ResolutionDecision.NEEDS_REVIEW

    uncertainty = min(1.0, (1.0 - score) + 0.2 * len(contradictions))
    return ResolutionProposal(
        left_id=left.entity_id,
        right_id=right.entity_id,
        decision=decision,
        score=score,
        signals=signals,
        supporting_evidence_ids=supporting,
        contradicting_evidence_ids=contradicting,
        uncertainty=uncertainty,
        explanation=_explain(decision, active, contradictions),
        requires_human_review=decision is not ResolutionDecision.NO_MATCH,
    )


def resolve_candidates(
    snapshot: EntitySnapshot,
    candidates: Iterable[EntitySnapshot],
    *,
    min_score: float = 0.5,
) -> list[ResolutionProposal]:
    """Resuelve una entidad contra varias candidatas, ordenadas por score."""
    proposals = [
        resolve(snapshot, candidate, min_score=min_score)
        for candidate in candidates
        if candidate.entity_id != snapshot.entity_id
    ]
    proposals.sort(key=lambda item: (-item.score, item.right_id))
    return proposals


__all__ = [
    "ResolutionDecision",
    "ResolutionProposal",
    "build_signals",
    "resolve",
    "resolve_candidates",
]
