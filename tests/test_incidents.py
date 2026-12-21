"""dipcast.incidents: one record shape, and what it flags for a reviewer. Fixtures only."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import advisories as adv

from dipcast import incidents as inc
from dipcast import official_advice as oa

FRENSHAM = "bw-ukj2310-11945"
NOW = datetime(2026, 10, 26, 19, 0, tzinfo=oa.TZ)


def run():
    return adv.run(fixtures=ROOT / "tests" / "fixtures" / "advisories", now=NOW, gazetteer=adv.Gazetteer.load(ROOT))


def approval(**change):
    d = next(d for d in run()["drafts"] if d["spot_id"] == FRENSHAM and d["source"]["key"] == "ea-open")
    return {**adv.review_entry(d), "restricts": True, **change}


def test_a_draft_keeps_unknowns_unknown():
    got = [inc.from_draft(d) for d in run()["drafts"]]
    assert got and all(i.restricts is None for i in got)
    ea = next(i for i in got if i.place_id == FRENSHAM and i.source == "ea-open")
    assert (ea.event_type, ea.verification, ea.expires_at, ea.published_at) == ("advice_against_bathing", "source_feed", None, "2026-06-19")


def test_freshness_never_ends_a_record_by_age_or_a_failed_read():
    i = inc.from_approval(approval())
    later = NOW + timedelta(days=60)
    assert i.freshness(NOW) == "fresh" and i.freshness(later) == "stale"
    check = {"drafts": {approval()["draft_id"]: {"flags": ["unverified"], "status": "open"}}}
    assert inc.from_approval(approval(), check).freshness(later) == "unverified"
    gone = {"drafts": {approval()["draft_id"]: {"flags": ["gone"], "status": "withdrawn"}}}
    assert inc.from_approval(approval(), gone).freshness(later) == "unverified"
    lifted = {"drafts": {approval()["draft_id"]: {"flags": [], "status": "lifted"}}}
    assert inc.from_approval(approval(), lifted).freshness(later) == "ended"
    assert inc.from_approval(approval(expiry="2026-10-25")).freshness(NOW) == "expired"


def test_merge_prefers_the_reviewed_record_and_carries_an_end():
    drafts = [inc.from_draft(d) for d in run()["drafts"] if d["spot_id"] == FRENSHAM]
    merged = inc.merge(drafts + [inc.from_approval(approval())])
    thread = [i for i in merged if i.thread == "ea:11945-20260619-142800"]
    assert len(thread) == 1 and thread[0].verification == "reviewed" and thread[0].restricts is True


def test_conflicts_flags_an_unreviewed_record_and_an_old_restriction():
    drafts = [inc.from_draft(d) for d in run()["drafts"] if d["spot_id"] == FRENSHAM]
    assert [c["kind"] for c in inc.conflicts(drafts, NOW)] == ["unshown"]
    assert inc.conflicts([inc.from_approval(approval())], NOW) == []
    old = inc.conflicts([inc.from_approval(approval())], NOW + timedelta(days=30))
    assert [c["kind"] for c in old] == ["ageing"]


def test_a_flood_alert_restricts_nothing_and_goes_stale_in_hours():
    i = inc.from_flood_alert({"severity": "Flood warning", "area": "River Test", "url": "https://example.org"},
                             {"id": "s", "name": "S"}, "2026-10-26T18:00:00Z")
    assert i.event_type == "flood_warning" and i.restricts is None
    assert i.freshness(NOW) == "fresh" and i.freshness(NOW + timedelta(hours=4)) == "stale"
    assert inc.conflicts([i], NOW) == []
    json.dumps(i.as_dict(NOW))
