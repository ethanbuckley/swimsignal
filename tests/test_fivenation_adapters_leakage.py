"""The adapter registry and the river-system leakage check (dipcast.fivenation.adapters, .leakage)."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from pathlib import Path

from dipcast.fivenation import adapters, leakage
from dipcast.fivenation.schema import (OGL_V3, Nation, Observation, SamplePurpose, Site, SiteKind, SourceDescriptor,
                                       Variable)

INVENTORY = Path(__file__).resolve().parents[1] / "data" / "research" / "source_inventory.v1.json"


def inventory():
    return {s["id"]: s for s in json.loads(INVENTORY.read_text())["sources"]}


def test_registry_ids_are_unique_and_in_the_inventory():
    ids = [a.source_id for a in adapters.REGISTRY]
    assert len(ids) == len(set(ids))
    inv = inventory()
    for a in adapters.REGISTRY:
        assert a.role in adapters.ROLES
        if a.inventory_id is not None:
            assert a.inventory_id in inv, a.inventory_id


def test_no_public_role_for_a_source_the_inventory_holds_back():
    inv = inventory()
    for a in adapters.REGISTRY:
        if a.role == "public" and a.inventory_id is not None:
            assert inv[a.inventory_id]["status"] in ("already_used", "ready_to_integrate"), a.source_id


def test_blocked_and_shadow_rows_say_what_is_needed():
    for a in adapters.REGISTRY:
        if a.role == "blocked":
            assert a.blocker, a.source_id


def test_every_nation_has_an_adapter_and_only_england_has_a_public_sewage_feed():
    for n in Nation:
        assert adapters.by_nation(n)
    assert [n for n in Nation if adapters.public_sewage_feed(n)] == [Nation.ENGLAND]


def test_static_adapter_conforms():
    d = SourceDescriptor("epa", Nation.IRELAND, "EPA", frozenset({Variable.ECOLI}), OGL_V3, timedelta(days=8))
    t = datetime(2026, 7, 1, tzinfo=UTC)
    site = Site("epa:1", "epa", Nation.IRELAND, SiteKind.COAST, 53.3, -6.2)
    row = Observation("epa:1", "epa", Variable.ECOLI, t, 50.0, unit="per_100ml", purpose=SamplePurpose.ROUTINE)
    a = adapters.StaticAdapter(d, [site], [row], t)
    assert isinstance(a, adapters.ProviderAdapter)
    assert a.normalise(a.fetch(None)) == ([site], [row])
    assert a.health().newest_reading == t
    with pytest.raises(ValueError):
        adapters.StaticAdapter(d, [Site("epa:2", "epa", Nation.WALES, SiteKind.RIVER, 52.0, -3.5)], [], t)


def test_river_systems_join_across_a_border():
    rs = leakage.RiverSystems()
    rs.join("wye-mouth", "severn-mouth", "mouth: shared estuary")
    rs.join("foyle-ni", "foyle-ie", "border: one river in two networks")
    rs.join("severn-mouth", "wye-mouth", "mouth: repeat")
    g = rs.groups()
    assert g == {"foyle-ie": ["foyle-ie", "foyle-ni"], "severn-mouth": ["severn-mouth", "wye-mouth"]}
    assert rs.joins[-1]["already_joined"]


def test_manifest_hash_ignores_order():
    a = leakage.HoldoutManifest("v1", frozenset({"b", "a"}))
    b = leakage.HoldoutManifest("v1", frozenset({"a", "b"}))
    assert a.sha256 == b.sha256 and len(a.sha256) == 64


def test_check_pretraining():
    m = leakage.HoldoutManifest("galileo-five-nation-v1", frozenset({"severn-mouth"}))
    systems = {"nrfa:1": "foyle-ie", "nrfa:2": "severn-mouth", "nrfa:3": None}
    ok = leakage.check_pretraining({"nrfa:1": 100, "era5:cell9": 500}, systems, m, place_free_sources=["era5"])
    assert ok["rows_checked"] == 100 and ok["manifest_sha256"] == m.sha256
    with pytest.raises(leakage.LeakageError, match="1 held-out"):
        leakage.check_pretraining({"nrfa:1": 100, "nrfa:2": 5}, systems, m)
    with pytest.raises(leakage.LeakageError, match="no river system"):
        leakage.check_pretraining({"nrfa:3": 5}, systems, m)
