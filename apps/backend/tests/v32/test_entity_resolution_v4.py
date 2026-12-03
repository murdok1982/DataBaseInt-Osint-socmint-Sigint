"""Tests de Entity Resolution v4 (REQ-07, AC-12)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.entity_resolution.resolver import (
    ResolutionDecision,
    resolve,
    resolve_candidates,
)
from app.services.entity_resolution.signals import (
    EntitySnapshot,
    Signal,
    SignalType,
    normalize_alias,
    normalize_name,
    normalize_phone,
)

NOW = datetime(2026, 7, 1, tzinfo=timezone.utc)


def _entity(entity_id: str, **kwargs: object) -> EntitySnapshot:
    return EntitySnapshot(entity_id=entity_id, **kwargs)


def test_shared_alias_alone_is_not_enough_to_merge() -> None:
    left = _entity("e-1", aliases=("El Lobo",), evidence_ids=("ev-1",))
    right = _entity("e-2", aliases=("el lobo",), evidence_ids=("ev-2",))
    proposal = resolve(left, right)
    assert proposal.decision is ResolutionDecision.NEEDS_REVIEW
    assert proposal.score < 0.5
    assert proposal.is_merge_applied is False
    assert proposal.requires_human_review is True
    assert "alias" in proposal.explanation.lower()


def test_no_signals_is_no_match() -> None:
    proposal = resolve(_entity("e-1"), _entity("e-2"))
    assert proposal.decision is ResolutionDecision.NO_MATCH
    assert proposal.requires_human_review is False


def test_strong_selector_proposes_merge_but_still_requires_review() -> None:
    left = _entity(
        "e-1",
        selectors={"passport": ("X1234567",)},
        names=("Ana Torres",),
        neighbor_ids=("org-1", "org-2"),
        evidence_ids=("ev-1",),
    )
    right = _entity(
        "e-2",
        selectors={"passport": ("x1234567",)},
        names=("Ana Torres",),
        neighbor_ids=("org-1", "org-3"),
        evidence_ids=("ev-2",),
    )
    proposal = resolve(left, right)
    assert proposal.decision is ResolutionDecision.PROPOSE_MERGE
    assert proposal.requires_human_review is True
    assert proposal.is_merge_applied is False
    assert proposal.score >= 0.9
    assert proposal.supporting_evidence_ids == ("ev-1", "ev-2")
    assert any(signal.signal_type is SignalType.GRAPH for signal in proposal.signals)
    assert "no es una identidad confirmada" in proposal.explanation


def test_conflicting_identifier_forces_review() -> None:
    left = _entity(
        "e-1", selectors={"passport": ("X1234567",)}, evidence_ids=("ev-1",)
    )
    right = _entity(
        "e-2", selectors={"passport": ("Z7654321",)}, evidence_ids=("ev-2",)
    )
    proposal = resolve(left, right)
    assert proposal.decision is ResolutionDecision.NEEDS_REVIEW
    assert proposal.contradicting_evidence_ids == ("ev-1", "ev-2")
    assert proposal.uncertainty > 0


def test_email_is_not_deterministic_by_itself() -> None:
    left = _entity("e-1", selectors={"email": ("shared@example.org",)})
    right = _entity("e-2", selectors={"email": ("shared@example.org",)})
    proposal = resolve(left, right)
    # El email compartido no está en STRONG_SELECTORS: no puede proponer fusión.
    assert proposal.decision is ResolutionDecision.NEEDS_REVIEW


def test_resolve_candidates_orders_by_score() -> None:
    target = _entity("target", names=("Ana Torres",), selectors={"passport": ("P1",)})
    weak = _entity("weak", aliases=("Ana",))
    strong = _entity("strong", names=("Ana Torres",), selectors={"passport": ("P1",)})
    proposals = resolve_candidates(target, [weak, strong])
    assert proposals[0].right_id == "strong"


def test_normalization_helpers() -> None:
    assert normalize_alias("  El   Lóbo  ") == "el lobo"
    assert normalize_name("Torres, Ana") == "ana torres"
    assert normalize_phone("+34 600-111-222") == "+34600111222"
    assert normalize_phone("600 111 222") == "600111222"


def test_signal_weight_cannot_exceed_type_maximum() -> None:
    with pytest.raises(ValueError):
        Signal(
            signal_type=SignalType.TEMPORAL,
            name="temporal",
            weight=0.9,
            matched=True,
            rationale="demasiado peso",
        )
