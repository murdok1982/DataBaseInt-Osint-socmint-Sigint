"""Evaluación reproducible de extracción/RAG (sin resultados inventados)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional


@dataclass(frozen=True)
class Claim:
    """Afirmación factual con sus citas."""

    text: str
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not (self.text or "").strip():
            raise ValueError("La afirmación no puede estar vacía.")


@dataclass(frozen=True)
class BenchmarkCase:
    """Caso etiquetado de evaluación."""

    case_id: str
    expected_entities: frozenset[str] = frozenset()
    predicted_entities: frozenset[str] = frozenset()
    expected_relations: frozenset[str] = frozenset()
    predicted_relations: frozenset[str] = frozenset()
    claims: tuple[Claim, ...] = ()
    available_evidence: frozenset[str] = frozenset()
    abstained: bool = False
    expected_abstain: bool = False
    contradiction_expected: bool = False
    contradiction_detected: bool = False
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    memory_mb: Optional[float] = None

    def __post_init__(self) -> None:
        if not (self.case_id or "").strip():
            raise ValueError("case_id es obligatorio.")
        if self.latency_ms < 0 or self.cost_usd < 0:
            raise ValueError("Latencia/coste no pueden ser negativos.")


def precision_recall_f1(
    expected: Iterable[str], predicted: Iterable[str]
) -> tuple[float, float, float]:
    """Precisión, recall y F1 micro para conjuntos de etiquetas."""
    expected_set, predicted_set = set(expected), set(predicted)
    true_positive = len(expected_set & predicted_set)
    false_positive = len(predicted_set - expected_set)
    false_negative = len(expected_set - predicted_set)
    if not expected_set and not predicted_set:
        return 1.0, 1.0, 1.0
    precision = true_positive / (true_positive + false_positive) if (true_positive + false_positive) else 0.0
    recall = true_positive / (true_positive + false_negative) if (true_positive + false_negative) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return precision, recall, f1


@dataclass(frozen=True)
class BenchmarkResult:
    cases: int
    entity_precision: float
    entity_recall: float
    entity_f1: float
    relation_precision: float
    relation_recall: float
    relation_f1: float
    groundedness: float
    citation_accuracy: float
    abstention_accuracy: float
    contradiction_detection: float
    false_positives: int
    false_negatives: int
    mean_latency_ms: float
    total_cost_usd: float
    mean_memory_mb: Optional[float]

    def to_dict(self) -> dict[str, object]:
        return {
            "cases": self.cases,
            "entity": {
                "precision": round(self.entity_precision, 4),
                "recall": round(self.entity_recall, 4),
                "f1": round(self.entity_f1, 4),
            },
            "relation": {
                "precision": round(self.relation_precision, 4),
                "recall": round(self.relation_recall, 4),
                "f1": round(self.relation_f1, 4),
            },
            "groundedness": round(self.groundedness, 4),
            "citation_accuracy": round(self.citation_accuracy, 4),
            "abstention_accuracy": round(self.abstention_accuracy, 4),
            "contradiction_detection": round(self.contradiction_detection, 4),
            "false_positives": self.false_positives,
            "false_negatives": self.false_negatives,
            "mean_latency_ms": round(self.mean_latency_ms, 2),
            "total_cost_usd": round(self.total_cost_usd, 6),
            "mean_memory_mb": self.mean_memory_mb,
        }


def _micro(
    cases: list[BenchmarkCase], expected_attr: str, predicted_attr: str
) -> tuple[float, float, float, int, int]:
    expected: list[str] = []
    predicted: list[str] = []
    for case in cases:
        expected.extend(getattr(case, expected_attr))
        predicted.extend(getattr(case, predicted_attr))
    precision, recall, f1 = precision_recall_f1(expected, predicted)
    fp = len(set(predicted) - set(expected))
    fn = len(set(expected) - set(predicted))
    return precision, recall, f1, fp, fn


def evaluate_benchmark(cases: Iterable[BenchmarkCase]) -> BenchmarkResult:
    """Agrega métricas; una lista vacía produce métricas 0 y no inventa datos."""
    items = list(cases)
    if not items:
        return BenchmarkResult(
            cases=0,
            entity_precision=0.0,
            entity_recall=0.0,
            entity_f1=0.0,
            relation_precision=0.0,
            relation_recall=0.0,
            relation_f1=0.0,
            groundedness=0.0,
            citation_accuracy=0.0,
            abstention_accuracy=0.0,
            contradiction_detection=0.0,
            false_positives=0,
            false_negatives=0,
            mean_latency_ms=0.0,
            total_cost_usd=0.0,
            mean_memory_mb=None,
        )

    ep, er, ef, efp, efn = _micro(cases=items, expected_attr="expected_entities", predicted_attr="predicted_entities")
    rp, rr, rf, _, _ = _micro(cases=items, expected_attr="expected_relations", predicted_attr="predicted_relations")

    claims = [claim for case in items for claim in case.claims]
    grounded = 0
    for case in items:
        for claim in case.claims:
            if claim.evidence_ids and all(
                evidence in case.available_evidence for evidence in claim.evidence_ids
            ):
                grounded += 1
    available = {evidence for case in items for evidence in case.available_evidence}
    citations = {evidence for claim in claims for evidence in claim.evidence_ids}
    valid_citations = citations & available
    groundedness = grounded / len(claims) if claims else 0.0
    citation_accuracy = len(valid_citations) / len(citations) if citations else 0.0

    abstain_correct = sum(1 for case in items if case.abstained == case.expected_abstain)
    abstention_accuracy = abstain_correct / len(items)
    contradiction_cases = [case for case in items if case.contradiction_expected]
    contradiction_detection = (
        sum(1 for case in contradiction_cases if case.contradiction_detected)
        / len(contradiction_cases)
        if contradiction_cases
        else 0.0
    )

    memory_values = [case.memory_mb for case in items if case.memory_mb is not None]
    return BenchmarkResult(
        cases=len(items),
        entity_precision=ep,
        entity_recall=er,
        entity_f1=ef,
        relation_precision=rp,
        relation_recall=rr,
        relation_f1=rf,
        groundedness=groundedness,
        citation_accuracy=citation_accuracy,
        abstention_accuracy=abstention_accuracy,
        contradiction_detection=contradiction_detection,
        false_positives=efp,
        false_negatives=efn,
        mean_latency_ms=sum(case.latency_ms for case in items) / len(items),
        total_cost_usd=sum(case.cost_usd for case in items),
        mean_memory_mb=(sum(memory_values) / len(memory_values) if memory_values else None),
    )


__all__ = [
    "BenchmarkCase",
    "BenchmarkResult",
    "Claim",
    "evaluate_benchmark",
    "precision_recall_f1",
]
