"""Every statutory E. coli sample at England's coastal and estuary bathing waters, 2012 to 2026, as one sample-history
file for samples.html (docs/SAMPLE-HISTORY-CONTRACT-v1.md, src/dipcast/sample_history.py). No request is made: the
samples were fetched for the coastal work and are read from where it left them.

- 2022 to 2026: data/research/coastal/samples.parquet (docs/COASTAL-BASELINES-2026-11.md, fetched 13 Nov 2026), E. coli
  and intestinal enterococci.
- 2012 to 2021: the Water Quality Archive answers fetched for the C1 backtest on 25 Nov 2026 (docs/
  COASTAL-C1-PROTOCOL-2026-11.md), E. coli only, in a directory outside the repo (--old). They are parsed by the
  backtest's own code, so the rows are the 65,350 it scored.

    uv run python scripts/export_sample_history_england.py --old ~/dipcast-scratch/coastal-c1-backtest
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts" / "coastal_c1"))
from dipcast import sample_history as sh  # noqa: E402

NEW = REPO / "data" / "research" / "coastal" / "samples.parquet"
SITES = REPO / "data" / "research" / "coastal" / "sites.csv"
CATALOGUE = REPO / "data" / "raw" / "coastal_catalogue.json"
MONTHS = (5, 6, 7, 8, 9)


def _q(v) -> str | None:
    return v if v in ("<", ">") else None


def _rows(df: pd.DataFrame, ie: bool) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in df.itertuples():
        has_ie = ie and pd.notna(r.ie)
        out.setdefault(r.site_id, []).append({
            "t": r.time.strftime("%Y-%m-%dT%H:%M"), "ecoli": float(r.ecoli), "q": _q(r.ecoli_qual),
            "ie": float(r.ie) if has_ie else None, "ie_q": _q(r.ie_qual) if has_ie else None})
    return out


def ratings() -> tuple[dict[str, dict], str]:
    doc = json.loads(CATALOGUE.read_text())
    out = {}
    for x in doc["items"]:
        a = x.get("latestComplianceAssessment") or {}
        value = ((a.get("complianceClassification") or {}).get("name") or {}).get("_value")
        year = str(a.get("_about", "")).rsplit("/", 1)[-1]
        if value and year.isdigit():
            out[x["eubwidNotation"]] = {"value": value, "year": int(year), "source": a["_about"]}
    return out, doc["fetched_at"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", type=Path, required=True, help="the C1 backtest's fetch directory (2012 to 2021)")
    ap.add_argument("--old-ie", type=Path, help="the 2012 to 2021 enterococci fetch (scripts/coastal_baselines/fetch.py)")
    ap.add_argument("--out", type=Path, default=sh.FILES["england_coast"])
    a = ap.parse_args(argv)
    import backtest   # scripts/coastal_c1/backtest.py: the parsing the backtest used

    new = pd.read_parquet(NEW)
    new = new[new["month"].isin(MONTHS)]
    old, info = backtest.backtest_rows(a.old)
    if set(old["year"]) & set(new["year"]):
        raise SystemExit("the two sets share a year")
    ie_info = None
    if a.old_ie:   # the same samples' intestinal enterococci, joined by the archive's own sample id
        sys.path.insert(0, str(REPO / "scripts" / "coastal_baselines"))
        import build
        ie, ie_info = build.observations(a.old_ie, "enterococci")
        if ie_info["groups_short_of_total"]:
            raise SystemExit(f"the enterococci fetch is short: {ie_info['groups_short_of_total'][:3]}")
        ie = ie.sort_values("value").drop_duplicates("sample_id", keep="last").set_index("sample_id")
        old["ie"], old["ie_qual"] = old["sample_id"].map(ie["value"]), old["sample_id"].map(ie["qual"])
        ie_info = {"results": ie_info["results"], "joined": int(old["ie"].notna().sum()),
                   "ecoli_samples_without": int(old["ie"].isna().sum()),
                   "not_joined": int((~ie.index.isin(old["sample_id"])).sum())}
    samples = _rows(old, ie=a.old_ie is not None)
    for k, v in _rows(new, ie=True).items():
        samples.setdefault(k, []).extend(v)
    st = pd.read_csv(SITES)
    rated, snap = ratings()
    sites = [{"id": r.site_id, "name": r.name, "kind": r.kind, "rating": rated.get(r.site_id),
              "district": r.district if isinstance(r.district, str) else None} for r in st.itertuples()]
    ledger = [json.loads(x) for x in (a.old / "ledger.jsonl").read_text().splitlines() if x.strip()]
    ie_ledger = [json.loads(x) for x in (a.old_ie / "ledger.jsonl").read_text().splitlines() if x.strip()] if a.old_ie else []
    manifest = json.loads((NEW.parent / "manifest.json").read_text())
    inputs = {
        "2022_2026": {"file": "data/research/coastal/samples.parquet", "sha256": hashlib.sha256(NEW.read_bytes()).hexdigest(),
                      "record": "docs/COASTAL-BASELINES-2026-11.md", "samples": int(len(new)),
                      "fetched": manifest["fetch"]["services"]["wqa"]["first_request"]},
        "2012_2021": {"record": "docs/COASTAL-C1-PROTOCOL-2026-11.md", "samples": int(len(old)),
                      "requests": len(ledger), "fetched": min(r["at"] for r in ledger),
                      "ledger_sha256": hashlib.sha256((a.old / "ledger.jsonl").read_bytes()).hexdigest(),
                      "parse": {k: info[k] for k in ("results", "purposes", "rows_in_season", "minutes_with_equal_results",
                                                    "minutes_with_different_results")},
                      "note": "The raw answers are kept outside the repo.",
                      **({"enterococci": {**ie_info, "requests": len(ie_ledger), "fetched": min(r["at"] for r in ie_ledger),
                                          "ledger_sha256": hashlib.sha256((a.old_ie / "ledger.jsonl").read_bytes()).hexdigest()}}
                         if ie_info else {"enterococci": None})},
        "months": "May to September"}
    doc = sh.export_england_coast(sites, samples, inputs, manifest["fetch"]["services"]["wqa"]["first_request"], snap)
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    # mtime 0 and no file name in the header, so the same samples give the same bytes
    a.out.write_bytes(gzip.compress(text, 9, mtime=0) if a.out.name.endswith(".gz") else text)
    print(a.out, doc["coverage"], doc["period"], f"{a.out.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
