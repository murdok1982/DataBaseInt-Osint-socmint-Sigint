"""Tests de gobierno de datos (REQ-11, AC-19, AC-20)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.governance.purpose import PurposeContext, PurposeError
from app.services.governance.pseudonymization import (
    Pseudonymizer,
    keyed_hash,
    mask_selector,
)
from app.services.governance.retention import (
    RetentionAction,
    RetentionPolicy,
    build_deletion_plan,
    evaluate_retention,
)
from app.services.governance.tlp import (
    TLP,
    TLPViolation,
    can_read,
    enforce_result_tlp,
    most_restrictive,
)

KEY = "clave-de-prueba-con-32-bytes-0123456789"


def test_tlp_order_and_clearance() -> None:
    assert most_restrictive([TLP.CLEAR, TLP.AMBER, TLP.GREEN]) is TLP.AMBER
    assert most_restrictive([TLP.AMBER, TLP.AMBER_STRICT]) is TLP.AMBER_STRICT
    assert can_read(TLP.RED, TLP.AMBER_STRICT) is True
    assert can_read(TLP.GREEN, TLP.AMBER) is False


def test_result_cannot_downgrade_evidence() -> None:
    with pytest.raises(TLPViolation):
        enforce_result_tlp([TLP.AMBER, TLP.RED], TLP.GREEN)
    assert enforce_result_tlp([TLP.GREEN, TLP.AMBER], TLP.RED) is TLP.RED


def test_keyed_hash_is_stable_and_domain_separated() -> None:
    first = keyed_hash("+34600111222", KEY, context="MSISDN")
    second = keyed_hash("+34600111222", KEY, context="MSISDN")
    other_domain = keyed_hash("+34600111222", KEY, context="IMSI")
    other_key = keyed_hash("+34600111222", "otra-clave-de-32-bytes-0000000000", context="MSISDN")
    assert first == second
    assert first != other_domain
    assert first != other_key
    assert "+34600111222" not in first


def test_mask_never_reveals_full_selector() -> None:
    assert mask_selector("analista@example.org", kind="EMAIL") == "a***@example.org"
    assert mask_selector("+34600111222", kind="MSISDN").endswith("1222")
    assert "*" in mask_selector("+34600111222", kind="MSISDN")
    assert mask_selector("192.168.10.25", kind="IPV4") == "192.168.***.***"
    assert "600111222" not in mask_selector("+34600111222", kind="MSISDN")


def test_pseudonymizer_requires_key_and_matches() -> None:
    with pytest.raises(ValueError):
        Pseudonymizer("corta")
    pseudo = Pseudonymizer(KEY)
    value = pseudo.pseudonymize("+34600111222", kind="MSISDN")
    assert value.masked.endswith("1222")
    assert value.token.startswith("p1_")
    assert pseudo.matches("+34600111222", value.token, kind="MSISDN")
    assert not pseudo.matches("+34600111223", value.token, kind="MSISDN")


def test_retention_decisions() -> None:
    policy = RetentionPolicy(
        name="osint-90d",
        days=90,
        legal_basis="Ley de archivo; revisión jurídica",
    )
    captured = datetime(2026, 1, 1, tzinfo=timezone.utc)
    keep = evaluate_retention(
        captured_at=captured,
        now=captured + timedelta(days=30),
        policy=policy,
        tlp=TLP.GREEN,
    )
    assert keep.action is RetentionAction.KEEP
    expired = evaluate_retention(
        captured_at=captured,
        now=captured + timedelta(days=120),
        policy=policy,
        tlp=TLP.GREEN,
    )
    assert expired.action is RetentionAction.EXPIRED
    assert expired.requires_human_approval is True
    review = evaluate_retention(
        captured_at=captured,
        now=captured + timedelta(days=10),
        policy=policy,
        tlp=TLP.RED,
    )
    assert review.action is RetentionAction.REVIEW


def test_deletion_plan_requires_human_approval() -> None:
    policy = RetentionPolicy(name="p", days=30, legal_basis="base legal")
    plan = build_deletion_plan(["ev-1", "ev-2", "ev-1"], policy)
    assert plan.evidence_ids == ("ev-1", "ev-2")
    assert plan.requires_human_approval is True
    assert plan.overwrite_passes >= 1


def test_purpose_context_validation() -> None:
    context = PurposeContext(
        mission_id="m-1",
        purpose="Analizar infraestructura autorizada",
        legal_basis="Orden interna 2026-01",
        operator_id="analyst-1",
    )
    context.assert_covers("m-1")
    with pytest.raises(PurposeError):
        context.assert_covers("m-2")
    with pytest.raises(PurposeError):
        PurposeContext(
            mission_id="",
            purpose="x",
            legal_basis="y",
            operator_id="z",
        )
