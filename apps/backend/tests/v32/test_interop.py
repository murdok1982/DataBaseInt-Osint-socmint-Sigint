"""Tests de interoperabilidad (REQ-12, AC-22)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.governance.tlp import TLP
from app.services.interop.geojson import GeoObservation, export_geojson
from app.services.interop.mitre import MitreError, TechniqueMapping, attack_navigator_layer
from app.services.interop.stix import (
    StixEntity,
    StixError,
    StixRelationship,
    export_stix_bundle,
)

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _entities() -> list[StixEntity]:
    return [
        StixEntity(
            entity_id="person-1",
            entity_type="Person",
            name="Ana Torres",
            tlp=TLP.AMBER,
            confidence=70,
            valid_from=NOW,
            aliases=("A. Torres",),
            evidence_ids=("ev-1",),
        ),
        StixEntity(
            entity_id="org-1",
            entity_type="Organization",
            name="ACME",
            tlp=TLP.GREEN,
            confidence=50,
            evidence_ids=("ev-2",),
        ),
    ]


def test_stix_bundle_is_deterministic_and_typed() -> None:
    first = export_stix_bundle(_entities())
    second = export_stix_bundle(_entities())
    assert first == second
    assert first["type"] == "bundle"
    assert first["id"].startswith("bundle--")
    assert first["spec_version"] == "2.1"
    types = {obj["type"] for obj in first["objects"]}
    assert "identity" in types
    assert "marking-definition" in types
    for obj in first["objects"]:
        assert "--" in obj["id"]


def test_stix_relationship_requires_existing_entities() -> None:
    entities = _entities()
    relationship = StixRelationship(
        relationship_id="rel-1",
        relationship_type="related-to",
        source_ref=entities[0].stix_id,
        target_ref=entities[1].stix_id,
        tlp=TLP.AMBER,
        confidence=40,
        evidence_ids=("ev-1", "ev-2"),
    )
    bundle = export_stix_bundle(entities, [relationship])
    relationships = [obj for obj in bundle["objects"] if obj["type"] == "relationship"]
    assert len(relationships) == 1
    assert relationships[0]["relationship_type"] == "related-to"

    orphan = StixRelationship(
        relationship_id="rel-2",
        relationship_type="related-to",
        source_ref=entities[0].stix_id,
        target_ref="identity--00000000-0000-0000-0000-000000000000",
    )
    with pytest.raises(StixError):
        export_stix_bundle(entities, [orphan])


def test_stix_rejects_unknown_type() -> None:
    with pytest.raises(StixError):
        StixEntity(entity_id="x", entity_type="Spaceship", name="X")


def test_mitre_layer() -> None:
    technique = TechniqueMapping(
        technique_id="T1566.001",
        tactic="initial-access",
        evidence_ids=("ev-1",),
        confidence=60,
    )
    layer = attack_navigator_layer([technique])
    assert layer["domain"] == "enterprise-attack"
    assert layer["techniques"][0]["techniqueID"] == "T1566.001"
    assert layer["techniques"][0]["score"] == 60
    with pytest.raises(MitreError):
        TechniqueMapping(technique_id="1566", tactic="initial-access")


def test_geojson_uses_area_for_approximate_positions() -> None:
    observations = [
        GeoObservation(
            observation_id="g-1",
            lat=40.4168,
            lon=-3.7038,
            precision_m=2500,
            observed_at=NOW,
            tlp=TLP.AMBER,
            evidence_ids=("ev-1",),
            label="Zona aproximada",
        ),
        GeoObservation(
            observation_id="g-2",
            lat=40.4170,
            lon=-3.7040,
            precision_m=30,
            observed_at=NOW,
            tlp=TLP.GREEN,
            evidence_ids=("ev-2",),
        ),
    ]
    collection = export_geojson(observations)
    assert collection["type"] == "FeatureCollection"
    assert collection["metadata"]["exact_position_claimed"] is False
    first, second = collection["features"]
    assert first["geometry"]["type"] == "Polygon"
    assert first["properties"]["geometry_kind"] == "uncertainty_area"
    assert second["geometry"]["type"] == "Point"
    assert second["properties"]["exact_position_claimed"] is False
    assert all(feature["properties"]["approximate"] is True for feature in collection["features"])
