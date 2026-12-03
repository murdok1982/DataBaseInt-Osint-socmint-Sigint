"""Tests de Source Intelligence (REQ-05, AC-09)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services.sources.independence import ReportReference, compute_independence
from app.services.sources.quality import evaluate_source
from app.services.sources.registry import SourceCategory, SourceProfile, SourceRegistry

NOW = datetime(2026, 5, 1, tzinfo=timezone.utc)


def _source(
    source_id: str,
    *,
    key: str = "publisher",
    reliability: str = "B",
    available: bool = True,
    validated_days_ago: int = 1,
    bias: float = 0.1,
    coverage: float = 0.7,
) -> SourceProfile:
    return SourceProfile(
        source_id=source_id,
        name=f"Fuente {source_id}",
        category=SourceCategory.OSINT,
        reliability=reliability,
        independence_key=key,
        last_validated_at=NOW - timedelta(days=validated_days_ago),
        terms_of_use="Uso autorizado para análisis",
        coverage=coverage,
        bias=bias,
        available=available,
        owner_known=True,
    )


def _ref(source_id: str, content: str, *, report_id: str = "", primary: str = "") -> ReportReference:
    return ReportReference(
        report_id=report_id or f"r-{source_id}-{content[:4]}",
        source_id=source_id,
        canonical_content_hash=content * 8,
        published_at=NOW,
        primary_source_id=primary,
    )


def test_republications_count_as_one_independent_source() -> None:
    registry = SourceRegistry()
    primary = registry.add(_source("primary", key="original"))
    replicas = [registry.add(_source(f"replica-{i}", key=f"copy-{i}")) for i in range(5)]
    refs = [_ref(primary.source_id, "noticia")]
    refs += [_ref(replica.source_id, "noticia") for replica in replicas]
    report = compute_independence(refs, registry)
    assert report.independent_count == 1
    assert report.effective_confirmations == 1
    assert report.duplicate_references == 5
    assert report.republication_ratio == 5 / 6
    assert "REPUBLICATIONS_DETECTED" in report.warnings
    assert "SHARED_CONTENT" in report.warnings


def test_distinct_sources_and_content_are_independent() -> None:
    registry = SourceRegistry()
    a = registry.add(_source("a", key="a"))
    b = registry.add(_source("b", key="b"))
    refs = [_ref(a.source_id, "alpha"), _ref(b.source_id, "beta")]
    report = compute_independence(refs, registry)
    assert report.independent_count == 2
    assert report.duplicate_references == 0


def test_shared_independence_key_groups_sources() -> None:
    registry = SourceRegistry()
    a = registry.add(_source("a", key="same-owner"))
    b = registry.add(_source("b", key="same-owner"))
    refs = [_ref(a.source_id, "uno"), _ref(b.source_id, "dos")]
    report = compute_independence(refs, registry)
    assert report.independent_count == 1
    assert "SHARED_INDEPENDENCE_KEY" in report.warnings


def test_primary_source_dependency_groups() -> None:
    registry = SourceRegistry()
    a = registry.add(_source("a", key="a"))
    b = registry.add(_source("b", key="b"))
    refs = [
        _ref(a.source_id, "original"),
        _ref(b.source_id, "derivado", primary=a.source_id),
    ]
    report = compute_independence(refs, registry)
    assert report.independent_count == 1


def test_unknown_source_is_flagged() -> None:
    registry = SourceRegistry()
    refs = [_ref("desconocida", "x")]
    report = compute_independence(refs, registry)
    assert "UNKNOWN_SOURCE" in report.warnings


def test_quality_penalizes_stale_unavailable_and_bias() -> None:
    fresh = evaluate_source(_source("fresh"), now=NOW)
    stale = evaluate_source(_source("stale", validated_days_ago=120), now=NOW)
    unavailable = evaluate_source(_source("down", available=False), now=NOW)
    biased = evaluate_source(_source("biased", bias=0.95), now=NOW)
    assert "STALE" in stale.warnings
    assert "UNAVAILABLE" in unavailable.warnings
    assert "HIGH_BIAS" in biased.warnings
    assert fresh.score.total > stale.score.total
    assert fresh.score.total > unavailable.score.total
    assert 0 <= stale.score.total <= 100


def test_republication_reduces_independence_component() -> None:
    source = _source("s")
    clean = evaluate_source(source, now=NOW, republication_ratio=0.0)
    replicated = evaluate_source(source, now=NOW, republication_ratio=0.8)
    assert replicated.score.independence < clean.score.independence
    assert "REPUBLICATIONS_DETECTED" in replicated.warnings
