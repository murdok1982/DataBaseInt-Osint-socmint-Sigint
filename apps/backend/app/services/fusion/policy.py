"""Política de salida de la fusión: prohibida la atribución automática."""

from __future__ import annotations

from app.services.fusion.correlation import CorrelationCandidate, CorrelationStatus


class AttributionForbidden(ValueError):
    """El candidato intentaba presentarse como identidad o hecho confirmado."""


_FORBIDDEN_KEYS = frozenset(
    {
        "identity",
        "attribution",
        "is_same_person",
        "confirmed_identity",
        "culprit",
        "causal",
    }
)


def assert_candidate_policy(candidate: CorrelationCandidate) -> bool:
    """Valida las invariantes de un candidato de fusión.

    :raises AttributionForbidden: si falta revisión humana, hay confianza fijada
        o se declara identidad/atribución.
    """
    if candidate.status is not CorrelationStatus.CANDIDATE:
        raise AttributionForbidden("La fusión solo puede emitir CANDIDATE.")
    if candidate.requires_human_review is not True:
        raise AttributionForbidden("Todo candidato exige revisión humana.")
    if candidate.confidence is not None:
        raise AttributionForbidden(
            "confidence debe ser null hasta que un analista lo valide."
        )
    if not candidate.explanation.strip():
        raise AttributionForbidden("El candidato necesita explicación.")
    payload = candidate.to_dict()
    forbidden = _FORBIDDEN_KEYS & set(payload)
    if forbidden:
        raise AttributionForbidden(
            f"Campos prohibidos en la salida: {sorted(forbidden)}"
        )
    return True


def sanitize_candidate(candidate: CorrelationCandidate) -> dict[str, object]:
    """Serializa un candidato validado, sin campos de atribución."""
    assert_candidate_policy(candidate)
    return candidate.to_dict()


__all__ = [
    "AttributionForbidden",
    "assert_candidate_policy",
    "sanitize_candidate",
]
