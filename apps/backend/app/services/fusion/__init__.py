"""ATENEA — fusión multi-INT (v3.2).

La fusión **no** atribuye identidades ni causalidad: produce candidatos con
evidencia de apoyo/contradicción, incertidumbre explícita y revisión humana.
"""

from app.services.fusion.admiralty import (
    AdmiraltyAssessment,
    AdmiraltyCode,
    Reliability,
    evaluate_assertion,
)
from app.services.fusion.correlation import (
    CorrelationCandidate,
    CorrelationStatus,
    Discipline,
    GeoPoint,
    Observation,
    correlate,
)
from app.services.fusion.policy import (
    AttributionForbidden,
    assert_candidate_policy,
)

__all__ = [
    "AdmiraltyAssessment",
    "AdmiraltyCode",
    "AttributionForbidden",
    "CorrelationCandidate",
    "CorrelationStatus",
    "Discipline",
    "GeoPoint",
    "Observation",
    "Reliability",
    "assert_candidate_policy",
    "correlate",
    "evaluate_assertion",
]
