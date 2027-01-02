"""Past-sample histories for the Republic of Ireland and Wales (src/dipcast/sample_history.py,
scripts/export_sample_histories.py, build_site.write_sample_histories, docs/SAMPLE-HISTORY-CONTRACT-v1.md): the export
reads only a fetch's raw answers and its ledger, keeps every value as the source gave it, joins NRW's two sources only
where they agree, and the build publishes only a file of this contract."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from dipcast import ireland, sample_history as sh, wales

ROOT = Path(__file__).resolve().parents[1]
IE_SAMPLE = ROOT / "tests" / "fixtures" / "sample_history_ireland_v1_sample.json"
NRW_RAW = ROOT / "data" / "raw" / "nrw_sample_history"
NRW_ALL = ROOT / "data" / "raw" / "nrw_sample_history_all"
# SHA-256 of each river water's entry in sample_history_wales 1.0.0 (main 3cd3007a), compact JSON, without its
# `rating`: 1.1.0 kept both byte for byte, and 1.1.1 changes only the rating (NRW's 2026 ratings, 4 December 2026).
WALES_1_0_0 = {"ukl2400-38620": "4d4c9cb4ddcd90e2870febafb736ccf03a55ca8a716ae471a16451bd45423f64",
               "ukl1401-37650": "c96b41ded11ae4290ccc01fd3ce8cd613d7a25e5bba6bd5bd95d96be40f4bcb3"}


def _build_site():
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site
    return build_site


def test_counts_keep_their_limits():
    assert sh.count("<10") == (10.0, "<")
    assert sh.count(">24196") == (24196.0, ">")
    assert sh.count(" 630 ") == (630.0, None)
    assert sh.count("0") == (0.0, None)
    for bad in ("", "n/a", None, True, "1,200"):
        assert sh.count(bad) is None


def test_over_the_line_never_reads_a_limit_as_a_count():
    assert sh.over(900, None, 900) is False          # exactly the line is not over
    assert sh.over(901, None, 900) is True
    assert sh.over(10000, "<", 900) is False         # below a limit is never over
    assert sh.over(2419, ">", 500) is True           # above a limit at or over the line is over
    assert sh.over(100, ">", 500) is False           # above 100 might be 101: not shown to be over
    assert sh.over(900, None, None) is None          # no line, no verdict


# ------------------------------------------------------------------ the export from raw pages
def _raw_ireland(tmp_path: Path, ins: list, outs: list, refuse: bool = False) -> Path:
    raw = tmp_path / "raw"
    raw.mkdir()
    locs = [{"beach_id": "IEWEBWC010_0000_0040", "beach_name": "Trá Mhór", "beach_type": "Identified Beach",
             "county_name": "Galway", "current_annual_water_quality_classification": "Excellent Quality",
             "current_annual_classification_year": 2025},
            {"beach_id": "BPNBF240000030001", "beach_name": "Lough Muckno", "beach_type": "Non-Identified Beach",
             "county_name": "Monaghan"}]
    files = {"locations.json": {"count": 2, "list": locs}, "in_p1.json": {"count": len(ins), "list": ins},
             "out_p1.json": {"count": len(outs), "list": outs}}
    with (raw / "ledger.jsonl").open("w") as f:
        for i, (name, body) in enumerate(files.items()):
            data = json.dumps(body).encode()
            (raw / name).write_bytes(data)
            f.write(json.dumps({"n": i + 1, "at": f"2026-11-13T15:2{i}:00+00:00", "url": f"https://data.epa.ie/{name}",
                                "status": 200, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "file": name}) + "\n")
        if refuse:
            f.write(json.dumps({"n": 4, "at": "2026-11-13T15:30:00+00:00", "url": "x", "status": 429, "bytes": 0,
                                "sha256": "", "file": None}) + "\n")
    return raw


def _m(i, key, day, ec, ie_, word="Excellent"):
    return {"monitoring_result_id": i, "beach_id": key, "beach_name": "Trá Mhór", "county_name": "Galway",
            "result_date": day, "e_coli_result": ec, "intestinal_enterococci_result": ie_, "sample_water_quality_status": word}


def test_ireland_export_keeps_every_value_as_the_epa_gave_it(tmp_path):
    ins = [_m(1, "IEWEBWC010_0000_0040", "2024-06-03", "<10", "<10"), _m(2, "IEWEBWC010_0000_0040", "2024-06-17", "620", "40", "Poor"),
           _m(3, "BPNBF240000030001", "2024-07-01", ">2419", "15", "Poor"), _m(4, "IEWEBWC010_0000_0040", "2024-07-01", "n/a", "10")]
    outs = [_m(5, "IEWEBWC010_0000_0040", "2024-10-02", "0", "1")]
    doc = sh.export_ireland(_raw_ireland(tmp_path, ins, outs))
    assert doc["schema"] == sh.SCHEMA and doc["nation"] == "ireland" and doc["dropped"] == {"e_coli": 1}
    tra = next(s for s in doc["sites"] if s["id"] == "IEWEBWC010_0000_0040")
    assert tra["kind"] == "coast" and tra["line"] == 500 and tra["rating"] == {"value": "Excellent", "year": 2025}
    assert tra["in"] == [["2024-06-03", "<10", "<10", "E"], ["2024-06-17", "620", "40", "P"]]
    assert tra["out"] == [["2024-10-02", "0", "1", "E"]]
    assert tra["summary"] == {"samples": 3, "first": "2024-06-03", "last": "2024-10-02", "over_line": 1, "below_limit": 1,
                              "above_limit": 0, "seasons": 1, "poor": 1, "out_of_season": 1}
    # The viewer's form of a water's samples, from the compact file: limits stay limits.
    rows = sh.ireland_site_samples(tra)
    assert [(r["t"], r["ecoli"], r["q"], r["season"], r["over"]) for r in rows] == [
        ("2024-06-03", 10, "<", "in", False), ("2024-06-17", 620, None, "in", True), ("2024-10-02", 0, None, "out", False)]
    lake = next(s for s in doc["sites"] if s["id"] == "BPNBF240000030001")
    assert lake["kind"] == "lake" and lake["line"] == 900 and lake["designated"] is False
    assert sh.ireland_site_samples(lake)[0]["over"] is True   # ">2419" is over 900


def test_ireland_export_refuses_a_ledger_with_a_refusal_or_a_changed_page(tmp_path):
    raw = _raw_ireland(tmp_path, [_m(1, "IEWEBWC010_0000_0040", "2024-06-03", "10", "10")], [], refuse=True)
    with pytest.raises(ValueError, match="refusal"):
        sh.export_ireland(raw)
    (tmp_path / "b").mkdir()
    raw2 = _raw_ireland(tmp_path / "b", [_m(1, "IEWEBWC010_0000_0040", "2024-06-03", "10", "10")], [])
    (raw2 / "in_p1.json").write_text(json.dumps({"count": 1, "list": []}))
    with pytest.raises(ValueError, match="differs from the ledger"):
        sh.export_ireland(raw2)


def test_ireland_export_refuses_pages_that_miss_rows(tmp_path):
    raw = _raw_ireland(tmp_path, [_m(1, "IEWEBWC010_0000_0040", "2024-06-03", "10", "10")], [])
    body = json.loads((raw / "in_p1.json").read_text())
    body["count"] = 5001   # the EPA counts more than the pages hold
    data = json.dumps(body).encode()
    (raw / "in_p1.json").write_bytes(data)
    lines = [json.loads(x) for x in (raw / "ledger.jsonl").read_text().splitlines()]
    for x in lines:
        if x["file"] == "in_p1.json":
            x["sha256"] = hashlib.sha256(data).hexdigest()
    (raw / "ledger.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    with pytest.raises(ValueError, match="pages hold"):
        sh.export_ireland(raw)


# ------------------------------------------------------------------ Wales
def test_nrw_sources_join_only_where_they_agree():
    a = {"2025-05-07T11:41": {"t": "2025-05-07T11:41", "ecoli": 45, "q": None, "ie": 10, "ie_q": "<", "reason": "statutory"},
         "2023-08-18T10:30": {"t": "2023-08-18T10:30", "ecoli": 350, "q": None, "ie": 135, "ie_q": None, "reason": "investigation"}}
    s = {"2025-05-07T11:41": {"t": "2025-05-07T11:41", "ecoli": 45, "q": None, "ie": 10, "ie_q": "<"},
         "2026-09-18T10:36": {"t": "2026-09-18T10:36", "ecoli": 1000, "q": None, "ie": 50, "ie_q": None}}
    out = sh.merge_wales(a, s)
    assert [(x["t"], x["src"], x["reason"], x["over"]) for x in out] == [
        ("2023-08-18T10:30", ["archive"], "investigation", False), ("2025-05-07T11:41", ["archive", "service"], "statutory", False),
        ("2026-09-18T10:36", ["service"], "statutory", True)]
    s["2025-05-07T11:41"]["ecoli"] = 46
    with pytest.raises(ValueError, match="disagree"):
        sh.merge_wales(a, s)


def test_wales_export_from_the_committed_snapshot():
    doc = sh.export_wales(NRW_RAW)
    hay, llandeilo = doc["sites"]
    assert (hay["id"], hay["station"], llandeilo["id"], llandeilo["station"]) == ("ukl2400-38620", "S5520068", "ukl1401-37650", "S6020030")
    # 37 archive samples at Hay, 30 of them also in the service; 22 and 16 at Llandeilo, with two September 2026 samples
    # only in the service (the archive copy is of 4 Oct 2026).
    assert (hay["summary"]["samples"], hay["summary"]["archive"], hay["summary"]["service"]) == (37, 37, 30)
    assert (llandeilo["summary"]["samples"], llandeilo["summary"]["archive"], llandeilo["summary"]["service"]) == (24, 22, 16)
    assert [x["t"] for x in llandeilo["samples"] if x["src"] == ["service"]] == ["2026-09-09T11:45", "2026-09-18T10:36"]
    assert (hay["summary"]["first"], hay["summary"]["last"], llandeilo["summary"]["last"]) == ("2023-08-18", "2026-09-07", "2026-09-18")
    # Hay's one "<10" E. coli stays a limit; none of either water's samples is flagged deviating.
    lt = [x for x in hay["samples"] if x["q"] == "<"]
    assert [(x["t"], x["ecoli"]) for x in lt] == [("2026-05-27T13:20", 10)]
    assert not any(x["deviating"] for s in doc["sites"] for x in s["samples"] if "deviating" in x)
    assert (hay["rating"]["value"], hay["rating"]["year"]) == ("Sufficient", 2026) and llandeilo["rating"]["value"] == "Poor"


def _row(wid, t, ec, ie_, rec, q="=", discounted=False, as_uri=False):
    it = {"_about": f"http://x/sample/point/1/date/{t[:10].replace('-', '')}/recordDate/{rec}",
          "bwq_bathingWater": f"http://x/id/bathing-water/{wid}" if as_uri else {"eubwidNotation": wid},
          "sampleDateTime": {"inXSDDateTime": {"_value": t}},
          "escherichiaColiCount": ec, "escherichiaColiQualifier": {"countQualifierNotation": q},
          "intestinalEnterococciCount": ie_, "intestinalEnterococciQualifier": {"countQualifierNotation": "="}}
    if discounted:
        it["discounted"] = {"_value": "true", "_datatype": "boolean"}
    if ec is None:
        del it["escherichiaColiCount"]
    return it


def test_service_rows_kept_once_the_later_record_where_they_differ():
    rows = [_row("ukl1100-1", "2013-08-26T15:00:00", 127, 27, "20130826"),
            _row("ukl1100-1", "2013-08-26T15:00:00", 127, 127, "20130927"),       # NRW's later record of it
            _row("ukl1100-1", "2013-08-05T15:55:00", 4500, 2200, "20130805"),
            _row("ukl1100-1", "2013-08-05T15:55:00", 4500, 2200, "20130805", discounted=True),
            _row("ukl1100-1", "2014-05-15T12:00:00", None, None, "20140515"),     # no E. coli: left out
            _row("ukd1102-2", "2012-06-01T10:00:00", 10, 10, "20120601", q="<", as_uri=True)]
    by, counts = sh.service_samples(rows)
    a = by["ukl1100-1"]
    assert a["2013-08-26T15:00"]["ie"] == 127 and "discounted" not in a["2013-08-26T15:00"]
    assert a["2013-08-05T15:55"] == {"t": "2013-08-05T15:55", "ecoli": 4500, "q": None, "ie": 2200, "ie_q": None, "discounted": True}
    assert by["ukd1102-2"]["2012-06-01T10:00"]["q"] == "<"   # a row naming its water only by address
    assert counts == {"rows": 6, "no_e_coli": 1, "listed_twice": 2, "records_differ": 1}


def test_service_pages_refuse_a_year_cut_short(tmp_path):
    import gzip
    page = lambda nxt: gzip.compress(json.dumps({"result": {"items": [], **({"next": "x"} if nxt else {})}}).encode())
    (tmp_path / "y2026_p00.json.gz").write_bytes(page(True))
    with pytest.raises(ValueError, match="do not end"):
        sh.service_pages(tmp_path)
    (tmp_path / "y2026_p02.json.gz").write_bytes(page(False))
    with pytest.raises(ValueError, match="not 0 to 1"):
        sh.service_pages(tmp_path)


def test_wales_1_1_keeps_the_two_river_waters_byte_for_byte_and_adds_every_listed_water():
    doc = sh.export_wales(NRW_RAW, NRW_ALL)
    by = {s["id"]: s for s in doc["sites"]}
    for k, sha in WALES_1_0_0.items():
        entry = {a: b for a, b in by[k].items() if a != "rating"}
        assert hashlib.sha256(json.dumps(entry, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest() == sha
    snap = json.loads((ROOT / "data" / "raw" / "wales_bathing_waters.json").read_text())
    listed = {s["id"]: s for s in wales.parse_sites(snap["site_items"])}
    assert set(by) == set(listed) and len(by) == 114
    for k, s in by.items():   # kind and line from NRW's list; compact rows for every water but the two
        assert s["kind"] == listed[k]["kind"] and s["line"] == {"coast": 500, "estuary": 500, "lake": 900, "river": 900}[s["kind"]]
        assert ("rows" in s) == (k not in WALES_1_0_0)
        assert len(sh.wales_site_samples(s)) == s["summary"]["samples"]
    assert doc["coverage"] == {"waters": 114, "with_samples": 114, "samples": 19746}
    assert doc["period"] == {"first": "2012-05-07", "last": "2026-09-18"} and doc["version"] == "1.1.1"
    assert doc["service_fetch"]["not_listed"]["samples"] == 100 and doc["service_fetch"]["years"] == list(range(2012, 2027))
    assert doc["fetched_at"] == "2026-11-29T13:08:00+00:00" and len(doc["requests"]) == 33


def test_wales_rows_read_back_with_their_limits_and_discounted_mark():
    site = {"line": 500, "rows": [["2013-08-01T13:25", ">10000", "3600", ""], ["2024-06-03T10:00", "<10", "<10", "d"]]}
    a, b = sh.wales_site_samples(site)
    assert (a["ecoli"], a["q"], a["over"], a["reason"], a["src"]) == (10000, ">", True, "in_season", ["service"])
    assert (b["ecoli"], b["q"], b["ie_q"], b["over"], b["discounted"]) == (10, "<", "<", False, True)


# ------------------------------------------------------------------ the committed files
def test_the_committed_files_are_this_contract_and_carry_their_credit():
    for nation in ("ireland", "wales"):
        doc, why = sh.read(nation)
        assert why is None, why
        assert sh.FILES[nation].stat().st_size < 1_000_000   # files over 1 MB stay out of git
        assert all(r["status"] == 200 for r in doc["requests"])
        assert doc["coverage"]["samples"] == sum(s["summary"]["samples"] for s in doc["sites"])
        assert doc["credit"] == sh.CREDITS[nation] and doc["claim"]["not_claimed"]
        assert set(doc["qualifiers"]) == {"<", ">"} and doc["methods"]
    # NRW's attribution statement, word for word as its record gives it on 13 Nov 2026.
    assert sh.CREDITS["wales"].startswith("Contains Natural Resources Wales information © Natural Resources Wales and "
                                          "Database Right. All rights Reserved.")
    ie_doc, _ = sh.read("ireland")
    assert ie_doc["epa_counts"] == {"in": 25895, "out": 1034} and ie_doc["coverage"]["samples"] == 26929
    assert ie_doc["period"] == {"first": "2014-05-22", "last": "2026-11-04"}
    w_doc, _ = sh.read("wales")
    assert w_doc["version"] == "1.1.1" and w_doc["coverage"]["waters"] == 114
    assert "two waters" not in json.dumps(w_doc) and w_doc["source"]["name"].startswith("NRW bathing water quality")


def test_nothing_is_read_from_a_foreign_or_missing_file(tmp_path):
    assert sh.read("ireland", tmp_path / "none.json") == (None, "no export in this build")
    p = tmp_path / "x.json"
    p.write_text(json.dumps({"schema": sh.SCHEMA, "version": "2.0.0", "nation": "ireland"}))
    assert sh.read("ireland", p)[0] is None
    p.write_text(json.dumps({"schema": sh.SCHEMA, "version": "1.0.0", "nation": "wales"}))
    assert sh.read("ireland", p)[0] is None   # Wales's file is not Ireland's


# ------------------------------------------------------------------ the build and the coverage page
def test_the_build_splits_each_file_into_an_index_and_a_file_a_water(tmp_path):
    bs = _build_site()
    (tmp_path / "data" / "research" / "history").mkdir(parents=True)
    (tmp_path / "data" / "research" / "ecoli.json").write_text("{}")   # another writer's file is left alone
    h = bs.write_sample_histories(tmp_path, {"ireland": IE_SAMPLE})
    assert h["ireland"]["available"] and h["ireland"]["waters"] == 4 and h["wales"]["waters"] == 114
    assert (tmp_path / "data" / "research" / "ecoli.json").read_text() == "{}"
    out = tmp_path / "data" / "research" / "history"
    index = json.loads((out / "ireland.json").read_text())
    assert index["available"] and "requests" not in index and index["credit"] == sh.CREDITS["ireland"]
    for x in index["sites"]:
        assert not {"in", "out", "samples"} & set(x) and {"id", "name", "summary", "page", "line"} <= set(x)
    one = json.loads((out / "ireland" / "BPNBF070000020002.json").read_text())
    assert one["name"] == "Merrion Strand" and len(one["samples"]) == one["summary"]["samples"] == 402
    assert {"t", "ecoli", "q", "ie", "ie_q", "status", "season", "over"} <= set(one["samples"][0])
    hay = json.loads((out / "wales" / "ukl2400-38620.json").read_text())
    assert len(hay["samples"]) == 37 and hay["samples"][0]["src"] == ["archive"]
    wi = json.loads((out / "wales.json").read_text())
    assert not any({"rows", "samples"} & set(x) for x in wi["sites"]) and len(wi["sites"]) == 114
    aberdyfi = json.loads((out / "wales" / "ukl1200-39050.json").read_text())   # an estuary: service rows only
    assert "rows" not in aberdyfi and aberdyfi["line"] == 500 and len(aberdyfi["samples"]) == aberdyfi["summary"]["samples"]
    assert sum(bool(x.get("discounted")) for x in aberdyfi["samples"]) == aberdyfi["summary"]["discounted"] == 4
    # A file of another major version is not published; the index says why.
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": sh.SCHEMA, "version": "2.0.0", "nation": "ireland"}))
    h = bs.write_sample_histories(tmp_path, {"ireland": bad})
    assert h["ireland"]["available"] is False
    assert json.loads((out / "ireland.json").read_text())["available"] is False
    assert not list((out / "ireland").iterdir())


def test_cards_link_to_every_sample(tmp_path):
    snap = {"fetched_at": "2026-11-13T15:00:00+00:00", "state": "live", "credit": ireland.CREDIT,
            "samples": {"state": "ok", "fetched_at": "2026-11-13T15:00:00+00:00", "season": 2026},
            "alerts": {"state": "ok", "fetched_at": "2026-11-13T15:00:00+00:00"}, "locations": {"state": "ok"},
            "sites": [{"id": "BPNBF070000020002", "name": "Merrion Strand", "county": "Dublin", "designated": False, "rating": None,
                       "season_restriction": False, "page": ireland.PAGE_URL.format("BPNBF070000020002"), "sample": {"state": "none"},
                       "alerts": []},
                      {"id": "IEXXBWC999_0000_0001", "name": "Nowhere", "county": "Cork", "designated": True, "rating": None,
                       "season_restriction": False, "page": ireland.PAGE_URL.format("IEXXBWC999_0000_0001"), "sample": {"state": "none"},
                       "alerts": []}]}
    assert sh.attach(snap, "ireland", IE_SAMPLE) == 1
    assert snap["sites"][0]["history"] == {"samples": 402, "first": "2016-01-04", "last": "2026-11-04"}
    html = ireland.render(snap)
    assert '<a href="samples.html#ireland=BPNBF070000020002">Every lab sample, 2016 to 2026 (402)</a>' in html
    assert html.count("samples.html#ireland=") == 1
    snap_w = json.loads((ROOT / "data" / "raw" / "wales_bathing_waters.json").read_text())
    w = {"fetched_at": snap_w["fetched_at"], "state": "snapshot", "sites": [
        {**s, "sample": {"state": "none"}} for s in wales.parse_sites(snap_w["site_items"])]}
    assert sh.attach(w, "wales") == 114
    html = wales.render(w)
    assert 'href="samples.html#wales=ukl2400-38620">Every lab sample, 2023 to 2026 (37)</a>' in html
    assert 'href="samples.html#wales=ukl1401-37650">Every lab sample, 2023 to 2026 (24)</a>' in html
    assert html.count('class="wales-history"') == 114


# ------------------------------------------------------------------ England's coast and estuaries
def test_englands_coast_export_keeps_each_count_as_given_and_leaves_out_a_water_with_no_sample():
    sites = [{"id": "ukd5300-41300", "name": "Ainsdale", "kind": "coast", "rating": {"value": "Sufficient", "year": 2025}},
             {"id": "ukk4307-33900", "name": "No samples here", "kind": "estuary", "rating": None}]
    samples = {"ukd5300-41300": [{"t": "2022-06-01T10:00", "ecoli": 600.0, "q": None, "ie": 110.0, "ie_q": None},
                                 {"t": "2012-05-04T11:40", "ecoli": 10.0, "q": "<", "ie": None, "ie_q": None},
                                 {"t": "2014-07-01T09:30", "ecoli": 10000.0, "q": ">", "ie": None, "ie_q": None}]}
    doc = sh.export_england_coast(sites, samples, {"months": "May to September"}, "2026-11-13T15:19:09+00:00", "2026-10-03")
    assert (doc["schema"], doc["version"], doc["nation"]) == (sh.SCHEMA, "1.1.2", "england_coast")
    assert doc["coverage"] == {"waters": 2, "with_samples": 1, "samples": 3} and [s["id"] for s in doc["sites"]] == ["ukd5300-41300"]
    one = doc["sites"][0]
    assert one["rows"] == [["2012-05-04T11:40", "<10", ""], ["2014-07-01T09:30", ">10000", ""], ["2022-06-01T10:00", "600", "110"]]
    assert one["line"] == 500 and one["page"].endswith("profile.html?site=ukd5300-41300")
    assert one["district"] is None
    assert one["summary"] == {"samples": 3, "first": "2012-05-04", "last": "2022-06-01", "over_line": 2, "below_limit": 1,
                              "above_limit": 1, "seasons": 3}
    a, b, c = sh.site_samples("england_coast", one)
    assert (a["ecoli"], a["q"], a["ie"], a["over"], a["reason"], a["src"]) == (10, "<", None, False, "statutory", ["archive"])
    assert (b["q"], b["over"]) == (">", True) and (c["ecoli"], c["ie"], c["over"]) == (600, 110, True)
    assert doc["credit"] == sh.CREDITS["england_coast"] and doc["claim"] == sh.CLAIM


def test_the_committed_coast_file_is_this_contract_under_a_megabyte():
    doc, why = sh.read("england_coast")
    assert why is None, why
    assert sh.FILES["england_coast"].stat().st_size < 1_000_000   # files over 1 MB stay out of git: it is gzipped
    assert doc["coverage"]["samples"] == sum(s["summary"]["samples"] for s in doc["sites"]) == 98_218
    assert doc["coverage"]["with_samples"] == len(doc["sites"]) == 407
    assert doc["period"] == {"first": "2012-05-01", "last": "2026-09-26"}
    assert {s["kind"] for s in doc["sites"]} == {"coast", "estuary"} and all(s["line"] == 500 for s in doc["sites"])
    assert all(s["district"] for s in doc["sites"]) and next(s for s in doc["sites"] if s["name"] == "Ainsdale")["district"] == "Sefton"
    for s in doc["sites"]:
        ts = [r[0] for r in s["rows"]]
        assert ts == sorted(ts) and len(set(ts)) == len(ts) and all(t[5:7] in ("05", "06", "07", "08", "09") for t in ts)
        assert all(sh.count(r[1]) for r in s["rows"]) and len(sh.site_samples("england_coast", s)) == s["summary"]["samples"]
        # 1.1.0: every sample before 2026 has its enterococci count, each a count as the archive gives it.
        assert all(r[2] and sh.count(r[2]) for r in s["rows"] if r[0] < "2026")
    assert doc["inputs"]["2012_2021"]["samples"] + doc["inputs"]["2022_2026"]["samples"] == 98_218
    ie = doc["inputs"]["2012_2021"]["enterococci"]
    assert ie["joined"] == doc["inputs"]["2012_2021"]["samples"] == 65_350 and ie["ecoli_samples_without"] == 0
    assert sum(1 for s in doc["sites"] for r in s["rows"] if not r[2]) == 57
    # 1.1.2: each count is from the E. coli result's own sampling point. Calshot's 15 July 2021 read 3000 (another
    # beach's sample with the same id) where the archive has <10.
    calshot = next(s for s in doc["sites"] if s["id"] == "ukj3308-16900")
    assert next(r for r in calshot["rows"] if r[0] == "2021-07-15T13:27")[2] == "<10"


def test_enterococci_join_keys_on_the_sampling_point_and_the_sample_id():
    """The archive reuses a sample id at different sampling points."""
    import pandas as pd
    sys.path.insert(0, str(ROOT / "scripts" / "coastal_baselines"))
    import build
    rows = pd.DataFrame({"wqa_point": ["A", "B", "C"], "sample_id": ["1", "1", "2"], "ecoli": [10.0, 20.0, 30.0]})
    ie = pd.DataFrame({"wqa_point": ["B", "A", "D"], "sample_id": ["1", "1", "2"], "value": [3000.0, 10.0, 50.0],
                       "qual": ["=", "<", "="]})
    out, not_joined = build.with_enterococci(rows, ie)
    assert out["ie"].tolist()[:2] == [10.0, 3000.0] and out["ie_qual"].tolist()[:2] == ["<", "="]
    assert pd.isna(out["ie"][2]) and not_joined == 1


def test_the_build_writes_the_coasts_index_and_a_file_a_water_and_the_card_links_them(tmp_path):
    bs = _build_site()
    h = bs.write_sample_histories(tmp_path)
    assert h["england_coast"] == {"available": True, "waters": 407, "samples": 98_218, "last": "2026-09-26", "version": "1.1.2"}
    out = tmp_path / "data" / "research" / "history"
    index = json.loads((out / "england_coast.json").read_text())
    assert index["nation"] == "england_coast" and not any("rows" in x for x in index["sites"]) and "inputs" in index
    one = json.loads((out / "england_coast" / "ukd5300-41300.json").read_text())
    assert one["name"] == "Ainsdale" and "rows" not in one and len(one["samples"]) == one["summary"]["samples"] == 274
    from dipcast import coastal
    snap = {"sites": [{"id": "ukd5300-41300", "name": "Ainsdale", "kind": "coast", "rating": None, "advice": {"state": "unavailable"}},
                      {"id": "ukx0000-00000", "name": "Nowhere", "kind": "coast", "rating": None, "advice": {"state": "unavailable"}}]}
    assert sh.attach(snap, "england_coast") == 1
    lines = coastal.card_lines(snap["sites"][0], snap)
    assert '<a href="samples.html#coast=ukd5300-41300">Every lab sample, 2012 to 2026 (274)</a>' in lines
    assert not any("samples.html" in x for x in coastal.card_lines(snap["sites"][1], snap))


# ------------------------------------------------------------------ Northern Ireland
NI_RAW = ROOT / "data" / "raw" / "daera_sample_history"


def test_daeras_dates_are_read_in_each_form_and_a_year_slip_takes_the_pages_year():
    assert sh.daera_day("26/05/2026", 2026) == ("2026-05-26", False)
    assert sh.daera_day("30 May 2017", 2017) == ("2017-05-30", False)
    assert sh.daera_day("4 Sept 2017", 2017) == ("2017-09-04", False) and sh.daera_day("8 Aug 2017", 2017) == ("2017-08-08", False)
    assert sh.daera_day("03/09/0219", 2019) == ("2019-09-03", True) and sh.daera_day("25/05/202", 2021) == ("2021-05-25", True)
    assert sh.daera_day("26 June 2016", 2017) == ("2017-06-26", True)
    assert sh.daera_day("Date", 2026) is None and sh.daera_day("31/02/2026", 2026) is None and sh.daera_day("3 Smarch 2020", 2020) is None
    page = ('<h3>Ballygalley</h3><table><tr><th>Date</th><th>E</th><th>IE</th></tr><tr><td>30 May 2017</td><td>10</td><td>10</td></tr>'
            '<tr><td>5 June 2017</td><td>10000</td><td>3300</td></tr><tr><td>soon</td><td>1</td><td>1</td></tr></table>')
    got, odd, fixed = sh.parse_daera(page, 2017)
    assert got == {"Ballygalley": [("2017-05-30", "10", "10"), ("2017-06-05", "10000", "3300")]} and odd == 1 and fixed == []
    assert sh.daera_site("Ballygalley", {"ballygally": "daera-1"}) == "daera-1"
    assert sh.daera_site("Murlough (Co Down)", {"murlough": "daera-2"}) == "daera-2" and sh.daera_site("Nowhere", {}) is None


def test_northern_irelands_file_is_every_row_of_daeras_pages():
    doc = sh.export_northern_ireland(NI_RAW)   # from the committed raw answers: no request
    held, why = sh.read("northern_ireland")
    assert why is None, why
    strip = lambda d: {k: v for k, v in d.items() if k != "generated_at"}   # noqa: E731
    assert strip(doc) == strip(held)
    assert sh.FILES["northern_ireland"].stat().st_size < 1_000_000
    assert doc["coverage"] == {"waters": 33, "with_samples": 33, "samples": 5072}
    assert doc["period"] == {"first": "2017-05-30", "last": "2026-09-16"}
    assert doc["rows_not_read"] == 0 and doc["not_listed"]["samples"] == 0 and doc["same_water_and_day_twice"] == 0
    assert [r[2:] for r in doc["dates_read_in_the_pages_year"]["rows"]] == [["25/05/202", "2021-05-25"], ["03/09/0219", "2019-09-03"],
                                                                         ["26 June 2016", "2017-06-26"]]
    assert all(r["status"] == 200 for r in doc["requests"]) and len(doc["requests"]) == 11
    assert doc["credit"] == sh.CREDITS["northern_ireland"] and doc["claim"] == sh.CLAIM and doc["methods"]
    for s in doc["sites"]:
        assert s["line"] == (900 if s["kind"] == "inland" else 500) and s["page"].startswith("https://www.daera-ni.gov.uk/")
        days = [r[0] for r in s["rows"]]
        assert days == sorted(days) and len(set(days)) == len(days) and all(2017 <= int(d[:4]) <= 2026 for d in days)
        a = sh.site_samples("northern_ireland", s)
        assert len(a) == s["summary"]["samples"] and all(x["reason"] == "in_season" and x["src"] == ["daera"] for x in a)


def test_the_build_writes_northern_irelands_index_and_the_card_links_it(tmp_path):
    bs = _build_site()
    h = bs.write_sample_histories(tmp_path)
    assert h["northern_ireland"] == {"available": True, "waters": 33, "samples": 5072, "last": "2026-09-16", "version": "1.0.0"}
    out = tmp_path / "data" / "research" / "history"
    index = json.loads((out / "northern_ireland.json").read_text())
    assert not any("rows" in x for x in index["sites"]) and len(index["sites"]) == 33
    first = index["sites"][0]
    one = json.loads((out / "northern_ireland" / f"{first['id']}.json").read_text())
    assert len(one["samples"]) == first["summary"]["samples"] and len(one["samples"][0]["t"]) == 10   # a date, no time
    from dipcast import northern_ireland as ni
    snap = {"fetched_at": "2026-12-04T12:00:00+00:00", "sites": [{"id": first["id"], "code": 1, "name": first["name"], "kind": first["kind"],
            "candidate": False, "inactive": False, "profile": first["page"], "indicator": None, "sampled_at": None}]}
    assert sh.attach(snap, "northern_ireland") == 1
    lines = ni.card_lines(snap["sites"][0], snap)
    n = first["summary"]["samples"]
    assert f'<a href="samples.html#ni={first["id"]}">Every lab sample, 2017 to 2026 ({n})</a>' in lines
