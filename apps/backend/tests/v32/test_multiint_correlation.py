"""Tests de Almirantazgo y correlación multi-INT (REQ-06, AC-10, AC-11)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.services.fusion.admiralty import AdmiraltyCode, evaluate_assertion
from app.services.fusion.correlation import (
    Discipline,
    GeoPoint,
    Observation,
    correlate,
)
from app.services.fusion.policy import AttributionForbidden, assert_candidate_policy

START = __import__("datetime").datetime(2026, 6, 1, 12, 0, tzinfo=__import__("datetime").timezone.utc)


def _obs(
    id_: str,
    discipline: Discipline,
    *,
    entity: str = "ent-1",
    seconds: int = 0,
    point: GeoPoint | None = None,
    precision: float | None = 20,
    evidence: tuple[str, ...] = ("ev-1",),
    attributes: dict[str, object] | None = None,
    selectors: tuple[str, ...] = (),
) -> Observation:
    return Observation(
        observation_id=id_,
        discipline=discipline,
        entity_id=entity,
        observed_at=START + timedelta(seconds=seconds),
        point=point,
        precision_m=precision,
        evidence_ids=evidence,
        attributes=attributes or {},
        selectors=selectors,
        summary=id_,
    )


def test_admiralty_parses_valid_code_and_rejects_invalid() -> None:
    code = AdmiraltyCode.parse("b2")
    assert code.value == "B2"
    assert code.source_reliability_score == 0.85
    assert code.information_credibility_score == 0.8
    with pytest.raises(ValueError):
        AdmiraltyCode.parse("Z9")
    with pytest.raises(ValueError):
        AdmiraltyCode.parse("B7")
    with pytest.raises(ValueError):
        AdmiraltyCode.parse("B")


def test_admiralty_keeps_components_separate() -> None:
    assessment = evaluate_assertion(
        "A1",
        extraction_confidence=0.9,
        correlation_quality=0.8,
        temporal_uncertainty_s=120,
        spatial_precision_m=30,
        evidence_ids=("ev-1",),
    )
    payload = assessment.to_dict()
    assert payload["components"]["source_reliability"] == 1.0
    assert payload["components"]["information_credibility"] == 1.0
    assert payload["components"]["extraction_confidence"] == 0.9
    assert payload["components"]["spatial_precision"] == "high"
    assert 0 <= payload["derived_confidence"] <= 100
    assert "not a calibrated probability" in payload["derived_confidence_label"]


def test_correlation_returns_candidate_without_confidence() -> None:
    left = _obs(
        "o-1",
        Discipline.SOCMINT,
        point=GeoPoint(40.4168, -3.7038),
        evidence=("ev-soc-1",),
    )
    right = _obs(
        "o-2",
        Discipline.SIGINT,
        seconds=120,
        point=GeoPoint(40.4170, -3.7040),
        evidence=("ev-sig-1",),
    )
    candidates = correlate([left, right], window_seconds=300, max_distance_m=500)
    assert len(candidates) == 1
    candidate = candidates[0]
    payload = candidate.to_dict()
    assert payload["status"] == "CANDIDATE"
    assert payload["confidence"] is None
    assert payload["requires_human_review"] is True
    assert set(payload["disciplines"]) == {"SOCMINT", "SIGINT"}
    assert payload["spatial_precision"]["exact_position_claimed"] is False
    assert payload["spatial_precision"]["approximate"] is True
    assert "no implica identidad" in payload["explanation"]
    assert payload["supporting_evidence"] == ["ev-sig-1", "ev-soc-1"]
    assert assert_candidate_policy(candidate) is True


def test_correlation_outside_window_is_empty() -> None:
    left = _obs("o-1", Discipline.OSINT)
    right = _obs("o-2", Discipline.SOCMINT, seconds=900)
    assert correlate([left, right], window_seconds=300, max_distance_m=1000) == []


def test_correlation_rejects_far_apart_points() -> None:
    left = _obs("o-1", Discipline.OSINT, point=GeoPoint(40.0, -3.0), precision=10)
    right = _obs("o-2", Discipline.SIGINT, point=GeoPoint(41.0, -3.0), precision=10)
    assert correlate([left, right], window_seconds=300, max_distance_m=100) == []


def test_correlation_without_coordinates_marks_spatial_not_assessed() -> None:
    left = _obs("o-1", Discipline.OSINT, point=None)
    right = _obs("o-2", Discipline.SOCMINT, seconds=10, point=None)
    candidates = correlate([left, right], window_seconds=60, max_distance_m=100)
    assert len(candidates) == 1
    assert candidates[0].spatial_precision["status"] == "not_assessed"
    assert "no se evalúa proximidad" in candidates[0].explanation


def test_conflicting_attributes_are_preserved() -> None:
    left = _obs(
        "o-1",
        Discipline.OSINT,
        attributes={"country": "ES"},
        evidence=("ev-a",),
    )
    right = _obs(
        "o-2",
        Discipline.SOCMINT,
        attributes={"country": "FR"},
        evidence=("ev-b",),
    )
    candidates = correlate([left, right], window_seconds=60, max_distance_m=100)
    assert len(candidates) == 1
    assert candidates[0].contradicting_evidence_ids == ("ev-a", "ev-b")
    assert "contradicción" in candidates[0].explanation


def test_selector_match_works_without_shared_entity() -> None:
    left = _obs("o-1", Discipline.OSINT, entity="", selectors=("domain:example.org",))
    right = _obs(
        "o-2", Discipline.SIGINT, entity="", selectors=("domain:example.org",), seconds=5
    )
    candidates = correlate([left, right], window_seconds=60, max_distance_m=100)
    assert len(candidates) == 1
    assert "selector" in candidates[0].match_basis


def test_policy_forbids_identity_and_confidence() -> None:
    left = _obs("o-1", Discipline.OSINT)
    right = _obs("o-2", Discipline.SOCMINT, seconds=1)
    candidate = correlate([left, right], window_seconds=60, max_distance_m=100)[0]
    import dataclasses

    with pytest.raises(AttributionForbidden):
        assert_candidate_policy(dataclasses.replace(candidate, confidence=0.9))
    with pytest.raises(AttributionForbidden):
        assert_candidate_policy(dataclasses.replace(candidate, requires_human_review=False))
