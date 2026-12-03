"""Tests dedicados del código Almirantazgo (AC-11)."""

from __future__ import annotations

import pytest

from app.services.fusion.admiralty import AdmiraltyCode, evaluate_assertion


@pytest.mark.parametrize("code", ["A1", "B2", "C3", "D4", "E5", "F6"])
def test_all_valid_admiralty_codes(code: str) -> None:
    parsed = AdmiraltyCode.parse(code)
    assert parsed.value == code


@pytest.mark.parametrize("code", ["", "A", "A0", "A7", "G1", "11", "A1B"])
def test_invalid_admiralty_codes_are_rejected(code: str) -> None:
    with pytest.raises(ValueError):
        AdmiraltyCode.parse(code)


def test_unknown_reliability_does_not_inflate_confidence() -> None:
    unknown = evaluate_assertion("F6", extraction_confidence=0.9, correlation_quality=0.9)
    known = evaluate_assertion("A1", extraction_confidence=0.9, correlation_quality=0.9)
    assert unknown.overall_confidence < known.overall_confidence
    assert unknown.to_dict()["components"]["source_reliability"] == 0.0
    assert unknown.to_dict()["components"]["information_credibility"] == 0.0


def test_temporal_and_spatial_labels() -> None:
    assessment = evaluate_assertion(
        "B2", temporal_uncertainty_s=60, spatial_precision_m=10
    )
    assert assessment.temporal_uncertainty_label == "high"
    assert assessment.spatial_precision_label == "high"
    coarse = evaluate_assertion(
        "B2", temporal_uncertainty_s=90000, spatial_precision_m=10000
    )
    assert coarse.temporal_uncertainty_label == "very_low"
    assert coarse.spatial_precision_label == "very_low"
    assert coarse.to_dict()["components"]["spatial_precision_m"] == 10000
