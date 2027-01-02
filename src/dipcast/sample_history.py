"""Past-sample histories outside England (docs/SAMPLE-HISTORY-CONTRACT-v1.md): every published lab sample at a bathing
water, with its date, from the official body that took it. Observations only: no forecast, no model, no estimate.

- The Republic of Ireland: the EPA's Bathing Water Open Data API (CC BY 4.0). Every in-season result from 22 May 2014
  and every voluntary out-of-season one, at each of the EPA's waters.
- Wales: Natural Resources Wales (Open Government Licence v3) at all 114 designated bathing waters. Every in-season
  sample NRW's bathing-water service holds from 2012, when its rows start to carry E. coli (data/raw/
  nrw_sample_history_all, fetched 29 Nov 2026). At the two river waters, The Warren at Hay-on-Wye and Llandeilo Swing
  Bridge, the Water Quality Archive's lab results at their bathing-water stations are joined to the service's samples
  of 13 Nov 2026 (data/raw/nrw_sample_history), as in 1.0.0.

scripts/export_sample_histories.py fetches the raw answers off CI and calls export_ireland / export_wales, which read
those answers only. The build splits each file into an index and one file a water (build_site.write_sample_histories)
for samples.html.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

SCHEMA, MAJOR = "swimsignal.sample-history", "1"
# 1.1.0 (Wales, 29 Nov 2026): the other 112 Welsh bathing waters added, their samples in the compact `rows`; nothing
# that 1.0.0 had was changed or removed.
# England's coast 1.1.0 (4 Dec 2026): the 2012 to 2021 enterococci added beside the E. coli counts; nothing else changed.
# 1.1.2 (26 Dec 2026): 172 of those enterococci counts, at 107 waters, had come from another water: the join used the
# archive's sample id, which is unique only within a sampling point. Each now carries its own.
VERSIONS = {"ireland": "1.0.0", "wales": "1.1.1", "england_coast": "1.1.2", "northern_ireland": "1.0.0"}
RESEARCH = Path(__file__).resolve().parents[2] / "data" / "research"
RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
FILES = {n: RESEARCH / f"sample_history_{n}.v1.json" for n in ("ireland", "wales", "northern_ireland")}
# England's coast is 3.2 MB as JSON, so it is committed gzipped (files over 1 MB stay out of git).
FILES["england_coast"] = RESEARCH / "sample_history_england_coast.v1.json.gz"

EPA = "https://data.epa.ie/bw/api/v1/"
EPA_LOCATIONS, EPA_IN_SEASON, EPA_OUT_SEASON = EPA + "locations", EPA + "measurements/in-season", EPA + "measurements/out-season"

# The two Welsh river bathing waters (data/raw/wales_bathing_waters.json) and the Water Quality Archive station at
# each, by the station's own name ("WYE @ THE WARREN BW", "Tywi Swing Bridge BW", station type "FRESHWATER - BATHING
# WATER"). Where both hold a sample, their E. coli and enterococci matched the service's exactly on 13 Nov 2026.
WALES_WATERS = (
    {"bw_id": "ukl2400-38620", "station": "S5520068", "name": "The Warren, Hay-on-Wye", "river": "Wye"},
    {"bw_id": "ukl1401-37650", "station": "S6020030", "name": "Llandeilo Swing Bridge", "river": "Tywi"},
)
NRW_PROFILE = "https://environment.data.gov.uk/wales/bathing-waters/profiles/profile.html?site={}"
DAERA_RESULTS = "https://www.daera-ni.gov.uk/articles/bathing-water-data-{}"
DAERA_YEARS = tuple(range(2026, 2016, -1))   # 2017 is the first year with a results page (4 Dec 2026)
EA_PROFILE = "https://environment.data.gov.uk/bwq/profiles/profile.html?site={}"
WQA_RECORD = "https://datamap.gov.wales/layers/geonode:nrw_water_quality_archive_stations/metadata_detail"
NRW_SERVICE = "https://environment.data.gov.uk/wales/bathing-waters/"
WQA_ECOLI, WQA_IE = "2348", "3723"   # "Escherichia coli : Confirmed : MF"; "Enterococci: Intestinal: Confirmed: MF"
WQA_REASONS = {"ENVIRONMENTAL MONITORING STATUTORY (EU DIRECTIVES)": "statutory",
               "PLANNED INVESTIGATION (NATIONAL AGENCY POLICY)": "investigation"}
STATUS = {"Excellent": "E", "Good": "G", "Sufficient": "S", "Poor": "P"}   # the EPA's word for each sample, one letter
COUNT = re.compile(r"([<>]?)(\d+(?:\.\d+)?)\Z")

# The credits, as each body asks on the day (13 Nov 2026, docs/SAMPLE-HISTORY-CONTRACT-v1.md). NRW's attribution
# statement is copied from the Water Quality Archive's record word for word, with its capitals; the Ordnance Survey
# line that follows it there is for the station map, which this file does not use.
CREDITS = {
    "ireland": ("Contains bathing water data from the Environmental Protection Agency (Ireland), Bathing Water Open Data "
                "API, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). SwimSignal reorders the "
                "EPA's samples by water and date and draws them; the values are the EPA's, unchanged."),
    "wales": ("Contains Natural Resources Wales information © Natural Resources Wales and Database Right. All rights "
              "Reserved. Open Government Licence v3.0."),
    "northern_ireland": ("Contains public sector information licensed under the Open Government Licence v3.0: DAERA "
                         "bathing water results."),
    "england_coast": ("Contains Environment Agency data, © Environment Agency copyright and/or database right, Open "
                      "Government Licence v3.0."),
}
SOURCES = {
    "northern_ireland": {"name": "DAERA bathing water data, yearly results pages, 2017 to 2026",
                         "publisher": "Department of Agriculture, Environment and Rural Affairs (Northern Ireland)",
                         "url": "https://www.daera-ni.gov.uk/articles/bathing-water-data-2026",
                         "licence": "Open Government Licence v3.0",
                         "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
                         "checked": "2026-12-04"},
    "england_coast": {"name": "Environment Agency Water Quality Archive, statutory bathing water samples",
                      "publisher": "Environment Agency", "url": "https://environment.data.gov.uk/water-quality",
                      "licence": "Open Government Licence v3.0",
                      "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
                      "checked": "2026-11-13"},
    "ireland": {"name": "EPA Bathing Water Open Data API", "publisher": "Environmental Protection Agency (Ireland)",
                "url": "https://data.epa.ie/api-list/bathing-water-open-data/", "licence": "CC BY 4.0",
                "licence_url": "https://creativecommons.org/licenses/by/4.0/", "checked": "2026-11-13",
                "licence_wording": "The data provided in the API is licensed under a Creative Commons Attribution 4.0 "
                                   "International License."},
    "wales": {"name": "NRW bathing water quality (in-season samples) at every Welsh bathing water, and NRW Water Quality "
                      "Archive at Hay-on-Wye and Llandeilo",
              "publisher": "Natural Resources Wales", "url": WQA_RECORD, "service": NRW_SERVICE,
              "licence": "Open Government Licence v3.0",
              "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
              "checked": "2026-11-13",
              "licence_wording": "Data may be re-used under the terms of the Open Government Licence providing it is "
                                 "done so, acknowledging both the source and NRW's copyright."},
}
# What may be said beside the samples, and what may not (the contract's lists).
CLAIM = {
    "public_wording": "Lab samples taken by the official body, each on the date shown. A sample describes the water at that "
                      "place and time only. SwimSignal makes no forecast here and adds no estimate.",
    "not_claimed": ["that the water was safe or unsafe on any day other than a sample's, or at any other time that day",
                    "anything about today's water",
                    "a rating: the official rating uses four seasons of scheduled samples by a set method",
                    "where any bacteria came from"],
}
QUALIFIERS = {
    "<": "Below the lab's lower limit: fewer than that number were found, possibly none. It is not a count of that number.",
    ">": "Above the lab's upper limit: more than that number, how many more is not known.",
}
METHODS = {
    "ireland": ["The EPA's data does not name a lab method for each sample.",
                "Lower limits differ from lab to lab: most give '<10', some '<1', and a few '<5', '<20' or '<50'. A plain "
                "count of 1 to 9 can only come from a lab whose limit is lower than 10.",
                "Upper limits also differ: '>2419' and '>24196' are the top of a most-probable-number tray, read neat or "
                "diluted ten times (inferred from the values; the EPA does not say), and '>2000', '>2005' or '>2010' come "
                "from other labs.",
                "A count of 0 is given as the EPA lists it.",
                "Each sample also has the EPA's own word for it, Excellent, Good, Sufficient or Poor, which the EPA "
                "assesses against the standards in the Bathing Water Quality Regulations 2008.",
                "In-season samples run from 22 May to 15 September. Samples outside those dates are voluntary, reported by "
                "some councils since 2016, and do not count towards a rating.",
                "Before its December report each year, the EPA keeps only the scheduled in-season samples of that season "
                "and drops the investigative ones, so a past season can lose samples between downloads (25,978 results on "
                "31 October 2026, 25,895 on 13 November 2026)."],
    "wales": ["E. coli: 'Escherichia coli : Confirmed : MF', counted by membrane filtration (the water is passed through a "
              "filter and the colonies that grow are counted) and confirmed by a further test, per 100 ml.",
              "Intestinal enterococci: 'Enterococci: Intestinal: Confirmed: MF', the same way, reported per 0.1 litre, which "
              "is 100 ml. The archive also holds a presumptive count before confirmation; this file keeps the confirmed "
              "one, which is the one NRW's bathing-water service gives.",
              "'<10' is below the lab's lower limit of 10 per 100 ml.",
              "The archive marks each result 'Low' or 'Low Additional' in its method_name column. NRW's record does not "
              "say what that means, so the file keeps it as given and the page does not use it.",
              "Every sample here is a spot sample from the river. None is flagged 'deviating', NRW's mark for a sample "
              "that failed the lab's acceptance checks.",
              "'Statutory' samples were taken for the bathing-water rules; 'investigation' samples were planned surveys, "
              "including those of 2023 before either water had a bathing season."],
}
METHODS["england_coast"] = [
    "Each sample is one the Environment Agency took for the bathing-water rules (its purpose code 'MS', statutory "
    "monitoring) at the water's sampling point, as its Water Quality Archive lists it.",
    "E. coli: the archive's determinand 2348, 'E. coli, confirmed, membrane filtration': the water is passed through a "
    "filter and the colonies that grow are counted, per 100 ml.",
    "Intestinal enterococci: the archive's determinand 3723, counted the same way, per 100 ml, from the same sample. "
    "57 samples of 2026 have no enterococci count in the copy and read 'not given'.",
    "Only samples taken from May to September are in this file. The bathing season in England runs from 15 May to 30 "
    "September, and the first samples are taken shortly before it opens.",
    "'<10' is below the lab's lower limit of 10 per 100 ml.",
    "2020 has 1,320 samples, about a fifth of the other seasons' count, and the first is from July.",
    "The 2022 to 2026 samples were copied from the archive on 13 November 2026, the 2012 to 2021 E. coli counts on 25 "
    "November 2026 and the 2012 to 2021 enterococci counts on 4 December 2026.",
]


METHODS["northern_ireland"] = [
    "DAERA's results pages give, for each sample, a date, E. coli and intestinal enterococci, each in colony-forming "
    "units per 100 ml. They give no time of day.",
    "The pages give no sign for a count at a limit. 10 is the lowest value in them and is shown as 10. It may stand for "
    "'below 10' (SwimSignal's reading, not DAERA's statement).",
    "A year's page lists the samples taken in that bathing season, 1 June to 15 September, with some from late May.",
    "The file starts in 2017, the first year DAERA has a results page for.",
    "A water is matched to DAERA's list by its name. A heading that matches no listed water is left out and counted "
    "in the file.",
]


# 1.1.0: what the page says of the Welsh samples. The first sentence is about every water; the archive's sentences
# (METHODS["wales"] above) are kept for the two river waters, the only ones with archive rows.
METHODS_WALES_ALL = [
    "At every Welsh bathing water, the samples are those NRW's bathing-water service lists as in-season samples, May to "
    "September, from 2012. Its older rows that were checked count faecal coliforms instead of E. coli, so no sample "
    "before 2012 is in this file.",
    "The service gives E. coli and intestinal enterococci per 100 ml, with a sign where the count is a limit. It does "
    "not name the lab method or say why a sample was taken, so the table says 'In-season sample'.",
    "Most counts given as a limit read '<10'. A few give another lower limit, from '<1' to '<440', and a few an upper "
    "one, '>9000' or '>10000'. Each is shown as NRW gives it.",
    "Nearly all the 2012 to 2014 rows are in the service's 'eaew' dataset, and every row from 2015 in its 'nrw' one.",
    "NRW marks some samples 'discounted', and the table says so beside each one. The service does not say why. "
    "SwimSignal's reading, not NRW's statement: under the bathing-water rules a discounted sample is not counted "
    "towards the rating.",
    "Where the service lists the same sample more than once, it is shown once. Where the records differ, the one NRW "
    "recorded last is shown.",
    "At the two river waters, The Warren at Hay-on-Wye and Llandeilo Swing Bridge, the samples are also joined to NRW's "
    "Water Quality Archive, which adds planned investigation samples and names the lab method. The sentences below "
    "are about Hay-on-Wye and Llandeilo only.",
    *METHODS["wales"]]


def count(text) -> tuple[float, str | None] | None:
    """('<10' -> (10.0, '<'), '630' -> (630.0, None)) from a count as a source gives it, or None."""
    if isinstance(text, bool) or text is None:
        return None
    m = COUNT.fullmatch(str(text).strip())
    return (float(m[2]), m[1] or None) if m else None


def _num(v: float):
    return int(v) if float(v).is_integer() else v


def over(v: float, q: str | None, line: int | None) -> bool | None:
    """Over the line, None without one. A '<' limit is never over it; a '>' limit is when the limit is at or above it."""
    if line is None:
        return None
    return False if q == "<" else (v >= line if q == ">" else v > line)


def summary(samples: list[dict], line: int | None) -> dict:
    """Counts for one water: samples, first and last dates, over the line, given as below or above a limit, and the
    EPA's Poor and out-of-season counts where the samples carry them."""
    ts = sorted(s["t"] for s in samples)
    out = {"samples": len(samples), "first": ts[0][:10] if ts else None, "last": ts[-1][:10] if ts else None,
           "over_line": sum(bool(s.get("over")) for s in samples) if line else None,
           "below_limit": sum(s["q"] == "<" for s in samples), "above_limit": sum(s["q"] == ">" for s in samples),
           "seasons": len({t[:4] for t in ts})}
    if any("status" in s for s in samples):
        out["poor"] = sum(s.get("status") == "Poor" for s in samples)
    if any("season" in s for s in samples):
        out["out_of_season"] = sum(s.get("season") == "out" for s in samples)
    return out


def _ledger(raw: Path) -> list[dict]:
    rows = [json.loads(x) for x in (raw / "ledger.jsonl").read_text().splitlines() if x.strip()]
    if not rows or any(r["status"] != 200 for r in rows):
        raise ValueError(f"{raw}: the ledger is empty or records a refusal; fetch again into a new directory")
    for r in rows:   # every page read is the page the ledger recorded (a .gz page as received, before gzip)
        if hashlib.sha256(_page_bytes(raw / r["file"])).hexdigest() != r["sha256"]:
            raise ValueError(f"{r['file']} differs from the ledger")
    return rows


def _page_bytes(path: Path) -> bytes:
    return gzip.decompress(path.read_bytes()) if path.name.endswith(".gz") else path.read_bytes()


def _doc(nation: str, rows: list[dict], sites: list[dict], extra: dict) -> dict:
    n = sum(s["summary"]["samples"] for s in sites)
    firsts, lasts = [s["summary"]["first"] for s in sites if s["summary"]["first"]], [s["summary"]["last"] for s in sites if s["summary"]["last"]]
    return {"schema": SCHEMA, "version": VERSIONS[nation], "nation": nation,
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "fetched_at": min(r["at"] for r in rows), "period": {"first": min(firsts), "last": max(lasts)},
            "source": SOURCES[nation], "credit": CREDITS[nation], "claim": CLAIM, "qualifiers": QUALIFIERS,
            "methods": METHODS_WALES_ALL if nation == "wales" else METHODS[nation],
            "lines": {"coast": 500, "estuary": 500, "lake": 900, "river": 900, "inland": 900},
            "requests": [{k: r[k] for k in ("at", "url", "status", "bytes", "sha256")} for r in rows],
            **extra, "coverage": {"waters": len(sites), "with_samples": sum(bool(s["summary"]["samples"]) for s in sites),
                                  "samples": n}, "sites": sites}


# ------------------------------------------------------------------ the Republic of Ireland
def ireland_samples(items: list[dict], season: str) -> tuple[dict[str, list[dict]], Counter]:
    """{beach id: samples} from the EPA's measurement rows, each {"t", "ecoli", "q", "ie", "ie_q", "status", "season",
    "id"}, and a count of rows left out by reason. A row without a readable id, date or E. coli count is left out."""
    from dipcast.ireland import ID
    out, dropped = {}, Counter()
    for m in items:
        key, day, ec = m.get("beach_id"), str(m.get("result_date") or ""), count(m.get("e_coli_result"))
        if not isinstance(key, str) or not ID.fullmatch(key):
            dropped["id"] += 1
        elif not re.fullmatch(r"\d{4}-\d\d-\d\d", day):
            dropped["date"] += 1
        elif ec is None:
            dropped["e_coli"] += 1
        else:
            ie = count(m.get("intestinal_enterococci_result"))
            word = m.get("sample_water_quality_status")
            out.setdefault(key, []).append({"t": day, "ecoli": _num(ec[0]), "q": ec[1], "ie": _num(ie[0]) if ie else None,
                                            "ie_q": ie[1] if ie else None, "status": word if word in STATUS else None,
                                            "season": season, "id": m.get("monitoring_result_id")})
    return out, dropped


def export_ireland(raw: Path) -> dict:
    """The EPA's every sample by water, from a fetch's raw pages (scripts/export_sample_histories.py)."""
    from dipcast import ireland as ie
    rows = _ledger(raw)
    pages = lambda k: [m for p in sorted(raw.glob(f"{k}_p*.json"), key=lambda x: int(x.stem.split("_p")[1]))
                       for m in json.loads(p.read_text())["list"]]
    counts = {k: json.loads((raw / f"{k}_p1.json").read_text())["count"] for k in ("in", "out")}
    ins, outs = pages("in"), pages("out")
    if (len(ins), len(outs)) != (counts["in"], counts["out"]):
        raise ValueError(f"pages hold {len(ins)} and {len(outs)} rows, the EPA counts {counts}")
    if len({m["monitoring_result_id"] for m in ins + outs}) != len(ins) + len(outs):
        raise ValueError("a result id appears twice")
    by_in, d1 = ireland_samples(ins, "in")
    by_out, d2 = ireland_samples(outs, "out")
    listed = {s["id"]: s for s in ie.parse_locations(json.loads((raw / "locations.json").read_text())["list"])}
    names = {m["beach_id"]: (ie._clean(m.get("beach_name")), ie._clean(m.get("county_name"))) for m in ins + outs}
    sites = []
    for key in sorted(set(listed) | set(by_in) | set(by_out), key=lambda k: (ie.fold((listed.get(k) or {}).get("name") or names[k][0]), k)):
        loc = listed.get(key)
        name, county = (loc["name"], loc["county"]) if loc else names[key]
        kind, kind_from = (loc["kind"], loc["kind_from"]) if loc else ie.water_kind(key, name)
        line = {"coast": 500, "estuary": 500, "lake": 900, "river": 900}.get(kind)
        samples = sorted(by_in.get(key, []) + by_out.get(key, []), key=lambda s: (s["t"], s["id"] or 0))
        for s in samples:
            s["over"] = over(s["ecoli"], s["q"], line)
        sites.append({"id": key, "name": name, "county": county, "listed": bool(loc),
                      "designated": loc["designated"] if loc else None, "kind": kind, "kind_from": kind_from, "line": line,
                      "rating": loc["rating"] if loc else None, "unrated_year": loc.get("unrated_year") if loc else None,
                      "page": loc["page"] if loc else ie.PAGE_URL.format(key),
                      "summary": summary(samples, line),
                      # Compact: [date, E. coli, enterococci, the EPA's word], E. coli and enterococci as the EPA gave them.
                      "in": [[s["t"], _raw(s["ecoli"], s["q"]), _raw(s["ie"], s["ie_q"]), STATUS.get(s["status"], "")]
                             for s in samples if s["season"] == "in"],
                      "out": [[s["t"], _raw(s["ecoli"], s["q"]), _raw(s["ie"], s["ie_q"]), STATUS.get(s["status"], "")]
                              for s in samples if s["season"] == "out"]})
    return _doc("ireland", rows, sites, {
        "columns": ["date", "e_coli", "intestinal_enterococci", "status"], "status_letters": {v: k for k, v in STATUS.items()},
        "epa_counts": counts, "dropped": dict(d1 + d2),
        "kinds_note": "A water's kind is ireland.water_kind's: the EPA's code for designated waters, a check for ten in "
                      "County Monaghan, else its name. A Lough or Loch with no check has kind 'unknown' and no line."})


def _raw(v, q) -> str | None:
    return None if v is None else f"{q or ''}{v:g}" if isinstance(v, float) else f"{q or ''}{v}"


def ireland_site_samples(site: dict) -> list[dict]:
    """A water's samples from the compact file as the viewer reads them: {"t", "ecoli", "q", "ie", "ie_q", "status",
    "season", "over"}, in date order."""
    letters = {v: k for k, v in STATUS.items()}
    out = []
    for season in ("in", "out"):
        for day, ec, ie_, st in site.get(season) or []:
            e, i = count(ec), count(ie_)
            out.append({"t": day, "ecoli": _num(e[0]), "q": e[1], "ie": _num(i[0]) if i else None, "ie_q": i[1] if i else None,
                        "status": letters.get(st), "season": season, "over": over(e[0], e[1], site.get("line"))})
    return sorted(out, key=lambda s: s["t"])


# ------------------------------------------------------------------ Wales
def wqa_samples(text: str, station: str) -> dict[str, dict]:
    """{"YYYY-MM-DDTHH:MM": sample} at one Water Quality Archive station, from its CSV rows: confirmed E. coli and
    intestinal enterococci with their signs ('<', '>' or '---'), the sampling reason, the method name and any
    deviating flag."""
    out: dict[str, dict] = {}
    for r in csv.DictReader(io.StringIO(text)):
        if r["station_number"] != station or r["parameter_shortname"] not in (WQA_ECOLI, WQA_IE):
            continue
        t = r["sampling_datetime"][:16].replace(" ", "T")
        s = out.setdefault(t, {"t": t, "reason": WQA_REASONS.get(r["sampling_reason"], "other"),
                               "reason_text": r["sampling_reason"], "mechanism": r["sampling_mechanism"],
                               "method_name": r["method_name"], "deviating": False})
        v = float(r["sample_value"])
        q = r["sign"] if r["sign"] in ("<", ">") else None
        if r["parameter_shortname"] == WQA_ECOLI:
            s["ecoli"], s["q"] = _num(v), q
        else:
            s["ie"], s["ie_q"] = _num(v), q
        s["deviating"] = s["deviating"] or (r.get("deviating_result") or "").strip().lower() == "yes"
    return {t: s for t, s in out.items() if "ecoli" in s}


def bwq_samples(items: list[dict]) -> dict[str, dict]:
    """{"YYYY-MM-DDTHH:MM": sample} from NRW's bathing-water service's in-season samples for one water."""
    from dipcast.wales import _count
    out = {}
    for it in items:
        t = str(((it.get("sampleDateTime") or {}).get("inXSDDateTime") or {}).get("_value") or "")[:16]
        ec = _count(it.get("escherichiaColiCount"), it.get("escherichiaColiQualifier"))
        ie_ = _count(it.get("intestinalEnterococciCount"), it.get("intestinalEnterococciQualifier"))
        if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", t) and ec:
            q = lambda c: None if c["qualifier"] == "=" else c["qualifier"]   # noqa: E731
            out[t] = {"t": t, "ecoli": _num(ec["value"]), "q": q(ec), "ie": _num(ie_["value"]) if ie_ else None,
                      "ie_q": q(ie_) if ie_ else None}
    return out


def merge_wales(archive: dict[str, dict], service: dict[str, dict], line: int = 900) -> list[dict]:
    """One list from both: a sample in both must hold the same counts (else ValueError); each says where it came from
    ("archive", "service" or both). A service-only sample has no sampling reason in the archive: it is "statutory",
    since the service lists only bathing-water samples."""
    out = []
    for t in sorted(set(archive) | set(service)):
        a, s = archive.get(t), service.get(t)
        if a and s and any(a.get(k) != s.get(k) for k in ("ecoli", "q", "ie", "ie_q")):
            raise ValueError(f"{t}: the archive and the service disagree: {a} {s}")
        x = {**(s or {}), **(a or {})}
        x.setdefault("reason", "statutory")
        x["src"] = [n for n, v in (("archive", a), ("service", s)) if v]
        x["over"] = over(x["ecoli"], x["q"], line)
        out.append(x)
    return out


def _wid(item: dict) -> str:
    """A service row's bathing-water id: the row names it, or (some 2012 rows) gives only its address."""
    b = item.get("bwq_bathingWater")
    return str(b.get("eubwidNotation") or "") if isinstance(b, dict) else str(b or "").rsplit("/", 1)[-1]


def service_pages(raw: Path) -> tuple[list[dict], list[int]]:
    """Every row of a wales_all fetch (scripts/export_sample_histories.py), and its years. Each year's pages must run
    from 0 without a gap, each page but the last saying there is a next one: a year cut short by the cap or a refusal
    stops the export."""
    items, years = [], sorted({int(p.name[1:5]) for p in raw.glob("y*_p*.json.gz")}, reverse=True)
    for y in years:
        pages = sorted(raw.glob(f"y{y}_p*.json.gz"))
        if [p.name for p in pages] != [f"y{y}_p{i:02d}.json.gz" for i in range(len(pages))]:
            raise ValueError(f"{y}: the pages are not 0 to {len(pages) - 1}")
        for i, p in enumerate(pages):
            res = json.loads(_page_bytes(p))["result"]
            if bool(res.get("next")) != (i < len(pages) - 1):
                raise ValueError(f"{p.name}: the year's pages do not end where the service says they do")
            items += res.get("items") or []
    return items, years


def service_samples(items: list[dict]) -> tuple[dict[str, dict[str, dict]], dict]:
    """{water id: {"YYYY-MM-DDTHH:MM": sample}} from the service's rows, as bwq_samples reads them, each sample also
    `discounted` where NRW marks it so, and counts of what was merged or left out. A sample listed twice (the same
    water and time, another record date) is kept once; where the records' counts differ, the latest record date's is
    kept. A row without a readable time or E. coli count is left out."""
    by: dict[tuple[str, str], list[tuple[str, dict, dict]]] = {}
    left_out = 0
    for it in items:
        one = bwq_samples([it])
        if not one:
            left_out += 1
            continue
        (t, x), = one.items()
        rec = str(it.get("_about") or "").rsplit("/recordDate/", 1)[-1]
        by.setdefault((_wid(it), t), []).append((rec, x, it))
    out: dict[str, dict[str, dict]] = {}
    twice = differ = 0
    for (wid, t), recs in by.items():
        recs.sort(key=lambda r: r[0])
        x = dict(recs[-1][1])
        if len(recs) > 1:
            twice += 1
            differ += len({json.dumps([r[1][k] for k in ("ecoli", "q", "ie", "ie_q")]) for r in recs}) > 1
        if any(str((r[2].get("discounted") or {}).get("_value", "")).lower() == "true" for r in recs
               if isinstance(r[2].get("discounted"), dict)):
            x["discounted"] = True
        out.setdefault(wid, {})[t] = x
    return out, {"rows": len(items), "no_e_coli": left_out, "listed_twice": twice, "records_differ": differ}


def _cell(v, q) -> str:
    return "" if v is None else f"{q or ''}{_num(v)}"


def export_wales(raw: Path, raw_all: Path | None = None) -> dict:
    """Every Welsh bathing water in NRW's list (data/raw/wales_bathing_waters.json): Hay-on-Wye and Llandeilo from
    `raw` (data/raw/nrw_sample_history, the archive joined to the service, unchanged from 1.0.0), every other water
    from `raw_all` (data/raw/nrw_sample_history_all, the service's every in-season sample from 2012), compact in
    `rows`. Without `raw_all`, the two river waters only, as 1.0.0."""
    rows = _ledger(raw)
    text = (raw / "wqa_rows.csv").read_text()
    zips = json.loads((raw / "wqa_zips.json").read_text())
    snap = json.loads((RAW / "wales_bathing_waters.json").read_text())
    from dipcast import wales as w
    rated = {s["id"]: s for s in w.parse_sites(snap["site_items"])}
    river = {}
    for x in WALES_WATERS:
        items = json.loads((raw / f"bwq_{x['bw_id']}.json").read_text())["result"]["items"]
        samples = merge_wales(wqa_samples(text, x["station"]), bwq_samples(items))
        r = rated.get(x["bw_id"]) or {}
        river[x["bw_id"]] = {"id": x["bw_id"], "name": x["name"], "river": x["river"], "kind": "river", "line": 900,
                             "station": x["station"], "rating": r.get("rating"), "page": NRW_PROFILE.format(x["bw_id"]),
                             "summary": {**summary(samples, 900), "archive": sum("archive" in s["src"] for s in samples),
                                         "service": sum("service" in s["src"] for s in samples),
                                         "investigation": sum(s["reason"] == "investigation" for s in samples)},
                             "samples": samples}
    extra = {}
    if raw_all is None:
        sites = list(river.values())
    else:
        rows_all = _ledger(raw_all)
        items, years = service_pages(raw_all)
        by, counts = service_samples(items)
        # The 13 Nov answers at the two river waters must hold what the 29 Nov pages hold for them.
        for x in WALES_WATERS:
            old = bwq_samples(json.loads((raw / f"bwq_{x['bw_id']}.json").read_text())["result"]["items"])
            new = {t: {k: v for k, v in s.items() if k != "discounted"} for t, s in by.get(x["bw_id"], {}).items()}
            if old != new:
                raise ValueError(f"{x['bw_id']}: the service's samples changed between the two fetches")
        sites = []
        for r in sorted(rated.values(), key=lambda s: s["name"].casefold()):
            if r["id"] in river:
                sites.append(river[r["id"]])
                continue
            line = {"coast": 500, "estuary": 500, "lake": 900, "river": 900}[r["kind"]]
            samples = [{**s, "over": over(s["ecoli"], s["q"], line)} for _, s in sorted(by.get(r["id"], {}).items())]
            sites.append({"id": r["id"], "name": r["name"], "kind": r["kind"], "line": line, "rating": r.get("rating"),
                          "page": NRW_PROFILE.format(r["id"]),
                          "summary": {**summary(samples, line), "service": len(samples),
                                      "discounted": sum(bool(s.get("discounted")) for s in samples)},
                          # Compact: [time, E. coli, enterococci, "d" where NRW marks the sample discounted], the counts
                          # with their signs as NRW gives them ("<10").
                          "rows": [[s["t"], _cell(s["ecoli"], s["q"]), _cell(s["ie"], s["ie_q"]), "d" if s.get("discounted") else ""]
                                   for s in samples]})
        unlisted = {k: len(v) for k, v in by.items() if k not in rated}
        rows = rows_all + rows   # the latest fetch first: `fetched_at` is its first request
        extra = {"rows_columns": ["time", "e_coli", "intestinal_enterococci", "flag"], "flags": {"d": "NRW marks the sample discounted"},
                 "service_fetch": {"raw": "data/raw/nrw_sample_history_all", "years": sorted(years),
                                   "first_request": rows_all[0]["at"], **counts,
                                   "not_listed": {"waters": sorted(unlisted), "samples": sum(unlisted.values()),
                                                  "why": "In the service's rows but not in NRW's list of Welsh bathing "
                                                         "waters (English ids, 2012 to 2013): left out."}},
                 "service_note": "NRW's service holds in-season samples from 2001 or earlier. Its rows before 2012 that "
                                 "were looked at (one page of 200, from 2001 to 2011) count faecal coliforms, not E. "
                                 "coli, so the file starts in 2012, the first year whose rows carry E. coli."}
    doc = _doc("wales", rows, sites, {
        "rating_snapshot": snap.get("fetched_at"),
        "archive": {"zips": zips, "read": "The zips as downloaded from NRW's DataMapWales folder on 4 Oct 2026 (their CSVs "
                    "dated 4 Oct 2026), copied read-only; data/raw/nrw_sample_history/wqa_rows.csv holds their rows at "
                    "the two stations."},
        "times": "Sample times as NRW gives them, to the minute, with no offset; read as local time in Wales (inferred: "
                 "the archive and the service agree to the minute and the times fall in the working day).", **extra})
    if raw_all is None:   # 1.0.0's file: its fetched_at, methods and version
        doc.update(version="1.0.0", methods=METHODS["wales"],
                   times="Sample times as NRW gives them, with no offset; read as local time in Wales (inferred: the "
                         "archive and the service agree to the minute and the times fall in the working day).")
    else:
        doc["fetched_at"] = rows_all[0]["at"]
    return doc


def wales_site_samples(site: dict) -> list[dict]:
    """A Welsh water's samples as the viewer reads them: the two river waters' as stored; every other water's from its
    compact `rows`, each {"t", "ecoli", "q", "ie", "ie_q", "reason": "in_season", "src": ["service"], "over"} and
    `discounted` where marked."""
    if "rows" not in site:
        return site.get("samples") or []
    out = []
    for t, ec, ie_, flag in site["rows"]:
        e, i = count(ec), count(ie_)
        x = {"t": t, "ecoli": _num(e[0]), "q": e[1], "ie": _num(i[0]) if i else None, "ie_q": i[1] if i else None,
             "reason": "in_season", "src": ["service"], "over": over(e[0], e[1], site.get("line"))}
        if flag == "d":
            x["discounted"] = True
        out.append(x)
    return out


# ------------------------------------------------------------------ the site
def read(nation: str, path: Path | None = None) -> tuple[dict | None, str | None]:
    """The committed file and None, or None and why it is not published (missing, another schema or major version)."""
    p = Path(path or FILES[nation])
    if not p.is_file():
        return None, "no export in this build"
    doc = json.loads(_page_bytes(p))
    if doc.get("schema") != SCHEMA or str(doc.get("version", "")).split(".")[0] != MAJOR or doc.get("nation") != nation:
        return None, f"export is {doc.get('schema')} {doc.get('version')} for {doc.get('nation')}, not {SCHEMA} {MAJOR}.x"
    return doc, None


# ------------------------------------------------------------------ Northern Ireland
_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"), 1)}
# The tables' name for a water the layer names otherwise (Brompton: 1 Nov 2026; Ballygalley, an older spelling: 4 Dec 2026).
DAERA_ALIASES = {"brompton": "brompton bay", "ballygalley": "ballygally"}


def _fold(name: str) -> str:
    import html as _html
    import unicodedata
    t = unicodedata.normalize("NFKD", _html.unescape(name)).encode("ascii", "ignore").decode().lower().replace("'", "")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def daera_day(text: str, year: int) -> tuple[str, bool] | None:
    """('2026-05-26', False) from '26/05/2026', '30 May 2017' or '4 Sept 2017' on the results page for `year`. The day
    and month are the cell's; the year is the page's, and the flag says the cell's year differed from it ('03/09/0219'
    on the 2019 page). None for anything else."""
    t = text.strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{1,4})", t)
    if m:
        d, mo, given = int(m[1]), int(m[2]), m[3]
    else:
        m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?\s+(\d{1,4})", t)
        mo = next((i for name, i in _MONTHS.items() if m and name[:3] == m[2].lower()[:3]), None)
        if not mo:
            return None
        d, given = int(m[1]), m[3]
    try:
        return datetime(year, mo, d).strftime("%Y-%m-%d"), given != str(year)
    except ValueError:
        return None


def parse_daera(page: str, year: int) -> tuple[dict[str, list[tuple[str, str, str]]], int, list[list]]:
    """({heading: [(day, E. coli, enterococci), ...]}, rows that could not be read, dates whose year was not the page's)
    from one yearly results page: a heading, the water's name, before each table of date, E. coli and intestinal
    enterococci."""
    import html as _html
    out, prev, odd, fixed = {}, 0, 0, []
    for m in re.finditer(r"(?s)<table.*?</table>", page):
        heads = re.findall(r"(?s)<h[2-4][^>]*>(.*?)</h[2-4]>", page[prev:m.start()])
        prev = m.end()
        name = _html.unescape(re.sub(r"<[^>]+>|\s+", " ", heads[-1])).strip() if heads else ""
        got = []
        for row in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", m[0]):
            cells = [_html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip() for x in re.findall(r"(?s)<td[^>]*>(.*?)</td>", row)]
            if not cells or not any(cells):
                continue
            day = daera_day(cells[0], year)
            if day and len(cells) >= 3 and count(cells[1]) and (count(cells[2]) or not cells[2]):
                got.append((day[0], cells[1], cells[2]))
                if day[1]:
                    fixed.append([name, cells[0], day[0]])
            else:
                odd += 1
        if name and got:
            out[name] = got
    return out, odd, fixed


def daera_site(name: str, by_name: dict[str, str]) -> str | None:
    """The listed water's id for a results-table heading: as written, then without "(Candidate)", "*", "Inland Bathing
    Water" and a trailing bracket ("Murlough (Co Down)"), then by DAERA_ALIASES (as scripts/export_typical_readings.py)."""
    plain = re.sub(r"\(candidate\)|\*|inland bathing water", "", name, flags=re.I).strip()
    for n in (name, plain, re.sub(r"\s*\([^)]*\)\s*$", "", plain)):
        f = _fold(n)
        if f in by_name:
            return by_name[f]
        if DAERA_ALIASES.get(f) in by_name:
            return by_name[DAERA_ALIASES[f]]
    return None


def export_northern_ireland(raw: Path) -> dict:
    """Every sample on DAERA's yearly results pages, 2017 to 2026, at the waters in DAERA's list, from the raw answers
    only (scripts/export_sample_histories.py fetch northern_ireland)."""
    from dipcast import northern_ireland as ni
    rows = _ledger(raw)
    listed = ni.parse(json.loads((raw / "layer.json").read_text())["features"])
    by_name = {_fold(x["name"]): x["id"] for x in listed}
    samples: dict[str, dict[str, dict]] = {}
    unmatched, odd, twice, fixed = Counter(), 0, 0, []
    for year in DAERA_YEARS:
        got, bad, typos = parse_daera(_page_bytes(raw / f"results_{year}.html.gz").decode("utf-8", "replace"), year)
        odd += bad
        fixed += [[year, *x] for x in typos]
        for name, items in got.items():
            sid = daera_site(name, by_name)
            if sid is None:
                unmatched[name] += len(items)
                continue
            for day, ec, ie_ in items:
                e, i = count(ec), count(ie_)
                twice += day in samples.get(sid, {})
                samples.setdefault(sid, {})[day] = {"t": day, "ecoli": _num(e[0]), "q": e[1], "ie": _num(i[0]) if i else None,
                                                    "ie_q": i[1] if i else None}
    sites = []
    for x in listed:
        line = 900 if x["kind"] == "inland" else 500
        ss = [{**v, "over": over(v["ecoli"], v["q"], line)} for _, v in sorted(samples.get(x["id"], {}).items())]
        sites.append({"id": x["id"], "name": x["name"], "kind": x["kind"], "line": line, "candidate": x["candidate"],
                      "page": x["profile"], "summary": summary(ss, line) if ss else {"samples": 0, "first": None, "last": None},
                      "rows": [[v["t"], _cell(v["ecoli"], v["q"]), _cell(v["ie"], v["ie_q"])] for v in ss]})
    return _doc("northern_ireland", rows, sites, {
        "rows_columns": ["date", "e_coli", "intestinal_enterococci"], "years": sorted(DAERA_YEARS),
        "times": "DAERA gives a date for each sample and no time.",
        "not_listed": {"headings": dict(sorted(unmatched.items())), "samples": sum(unmatched.values()),
                       "why": "A results-table heading that matches no water in DAERA's list: left out."},
        "rows_not_read": odd, "same_water_and_day_twice": twice,
        "dates_read_in_the_pages_year": {"rows": fixed, "why": "The cell's year was not the year of the page it is on "
                                         "(a slip such as '0219'): the day and month are kept and the page's year used."}})


def northern_ireland_site_samples(site: dict) -> list[dict]:
    """A Northern Irish water's samples as the viewer reads them, from its compact `rows` ([date, E. coli, enterococci])."""
    out = []
    for t, ec, ie_ in site["rows"]:
        e, i = count(ec), count(ie_)
        out.append({"t": t, "ecoli": _num(e[0]), "q": e[1], "ie": _num(i[0]) if i else None, "ie_q": i[1] if i else None,
                    "reason": "in_season", "src": ["daera"], "over": over(e[0], e[1], site.get("line"))})
    return out


def england_coast_site_samples(site: dict) -> list[dict]:
    """An English coastal water's samples as the viewer reads them, from its compact `rows` ([time, E. coli,
    enterococci]): each a statutory sample from the archive."""
    out = []
    for t, ec, ie_ in site["rows"]:
        e, i = count(ec), count(ie_)
        out.append({"t": t, "ecoli": _num(e[0]), "q": e[1], "ie": _num(i[0]) if i else None, "ie_q": i[1] if i else None,
                    "reason": "statutory", "src": ["archive"], "over": over(e[0], e[1], site.get("line"))})
    return out


def export_england_coast(sites: list[dict], samples: dict[str, list[dict]], inputs: dict, fetched_at: str,
                         rating_snapshot: str | None = None) -> dict:
    """England's coastal and estuary bathing waters. `sites`: each {"id", "name", "kind", "district", "rating"} in the EA's
    list (the district is the council area the EA files the water under, for the page's list);
    `samples`: by site id, each {"t": local time to the minute, "ecoli", "q", "ie", "ie_q"} ("q" None, "<" or ">").
    A water with no sample is left out. `inputs` says which files the samples were read from, with their hashes; no
    request is made here."""
    out = []
    for x in sorted(sites, key=lambda s: s["name"].casefold()):
        ss = sorted(samples.get(x["id"]) or [], key=lambda s: s["t"])
        if not ss:
            continue
        ss = [{**s, "over": over(s["ecoli"], s["q"], 500)} for s in ss]
        out.append({"id": x["id"], "name": x["name"], "kind": x["kind"], "district": x.get("district"), "line": 500,
                    "rating": x.get("rating"), "page": EA_PROFILE.format(x["id"]), "summary": summary(ss, 500),
                    "rows": [[s["t"], _cell(s["ecoli"], s["q"]), _cell(s.get("ie"), s.get("ie_q"))] for s in ss]})
    return {"schema": SCHEMA, "version": VERSIONS["england_coast"], "nation": "england_coast",
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"), "fetched_at": fetched_at,
            "period": {"first": min(s["summary"]["first"] for s in out), "last": max(s["summary"]["last"] for s in out)},
            "source": SOURCES["england_coast"], "credit": CREDITS["england_coast"], "claim": CLAIM,
            "qualifiers": QUALIFIERS, "methods": METHODS["england_coast"], "lines": {"coast": 500, "estuary": 500},
            "rating_snapshot": rating_snapshot, "inputs": inputs,
            "times": "Sample times as the archive gives them, to the minute, as local time in England.",
            "rows_columns": ["time", "e_coli", "intestinal_enterococci"],
            "coverage": {"waters": len(sites), "with_samples": len(out),
                         "samples": sum(s["summary"]["samples"] for s in out)}, "sites": out}


def site_samples(nation: str, site: dict) -> list[dict]:
    if nation == "england_coast":
        return england_coast_site_samples(site)
    if nation == "northern_ireland":
        return northern_ireland_site_samples(site)
    return ireland_site_samples(site) if nation == "ireland" else wales_site_samples(site)


def attach(snapshot: dict | None, nation: str, path: Path | None = None) -> int:
    """Each directory site with a history its `history` (samples, first and last dates), for the link on its card on
    the coverage page. Returns how many sites got one."""
    doc, why = read(nation, path)
    if why or not snapshot:
        return 0
    by = {s["id"]: s["summary"] for s in doc["sites"] if s["summary"]["samples"]}
    n = 0
    for site in snapshot.get("sites") or []:
        sm = by.get(site.get("id"))
        if sm:
            site["history"] = {k: sm[k] for k in ("samples", "first", "last")}
            n += 1
    return n


def history_line(h: dict) -> str:
    """The card's link text: "Every sample, 2014 to 2026 (162)". Plain text."""
    a, b = h["first"][:4], h["last"][:4]
    years = a if a == b else f"{a} to {b}"
    return f"Every lab sample, {years} ({h['samples']:,})"
