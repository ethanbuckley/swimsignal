"""Research Lab exhibit 9, "Warm weeks and algae": one file, prototypes/research-lab/algae-weather/reads.json, from the
frozen ALGAE-WEATHER model (docs/LAKE-ALGAE-WEATHER-2026-12.md) and its committed results. Offline: it fetches nothing.

    uv run python scripts/lab_algae_weather.py make --checks F --out DIR   # write the file
    uv run python scripts/lab_algae_weather.py check                       # the committed file against the results

`make` needs the two inputs the read used: #377's checks file (F, swimsignal-private/lake-algae-sat/out/checks.parquet)
and the weather table the model built (DIR/weather.parquet, ~/dipcast-scratch/algae-weather/out). Both must match the
hashes in frozen.json. It applies the frozen coefficients to every check, 2020 to 2026, and refits nothing. Before
writing, it scores the 2025-26 rows again and refuses unless the Brier scores equal read.json's.

`check` needs neither input: the result figures must equal the committed results, and the per-check chances in the file
must give read.json's Brier scores to the rounding the file keeps.

Fit seasons (2020-2024) are the rows the model was fitted on: their chances are in-sample and the page says so.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "lake-algae-weather"
FROZEN, READ, AFTER, DEV = (DOCS / f"{n}.json" for n in ("frozen", "read", "after_read", "dev"))
SPOTS = ROOT / "spots.csv"
OUT = ROOT / "prototypes" / "research-lab" / "algae-weather" / "reads.json"
SOURCES = (FROZEN, READ, AFTER, DEV)
DP = 4   # chances kept to 4 decimals: the recomputed Brier then sits within 1e-4 of read.json's
CREDIT = ("Environment Agency bathing water algae checks, Open Government Licence v3.0. Weather: ERA5-Land hourly "
          "reanalysis, Copernicus Climate Change Service (2026), contains modified Copernicus Climate Change Service information.")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _j(p: Path) -> dict:
    return json.loads(p.read_text())


def results() -> dict:
    """Every figure the page shows besides the checks, copied as the committed results give them."""
    fr, rd, af, dv = (_j(p) for p in SOURCES)
    w = fr["models"]["W"]
    return {
        "schema": "swimsignal.lab-algae-weather", "version": "1.0.0",
        "sources": {str(p.relative_to(ROOT)): _sha(p) for p in SOURCES},
        "record": "docs/LAKE-ALGAE-WEATHER-2026-12.md",
        "fit_seasons": fr["fit_seasons"], "read_seasons": fr["read_seasons"], "window_days": fr["window_days"],
        "fit": {"rows": fr["rows"], "events": fr["events"], "rate": fr["pooled_rate"]},
        "dev": {"gain": dv["loso_gain_W_vs_R2"], "brier": dv["loso_brier"]},
        "read": {k: rd[k] for k in ("rows", "events", "water_bodies_with_event", "rate", "B", "brier", "auc", "mean_pred",
                                     "conditions", "verdict")}
                | {"gain": rd["W_vs_R2"]["gain"], "ci95": rd["W_vs_R2"]["ci95"], "by_season": rd["W_vs_R2"]["by_season"],
                   "by_water_body": rd["W_vs_R2"]["by_water_body"], "calibration_ratio": rd["W_vs_R2"]["calibration_ratio"],
                   "W1_vs_R1": {k: rd["W1_vs_R1"][k] for k in ("gain", "ci95")}},
        "after": {"ci95_by_cell": af["ci95_by_cell"], "gain_without_water_body": af["gain_without_water_body"],
                  "gain_with_input_at_fit_mean": af["gain_with_input_at_fit_mean"],
                  "objectionable": af["objectionable_description"]},
        # the weather inputs' frozen weights, per standard deviation of the fit rows, and what one standard deviation is
        "weights": {k: {"per_sd": w["coef"][w["names"].index(k)], "sd": w["scale"][w["names"].index(k)]}
                    for k in ("tmax", "wind", "sun")},
        "credit": CREDIT,
    }


def make(checks: Path, out: Path) -> dict:
    sys.path.insert(0, str(ROOT / "scripts" / "lake_algae_weather"))
    import csv

    import model as m  # noqa: E402  the read's own code: rows, design and predict
    import numpy as np

    spec = _j(FROZEN)
    if m.sha(out / "weather.parquet") != spec["weather_sha256"]:
        raise SystemExit("weather.parquet differs from the frozen hash")
    allr = m.rows(checks, out)   # refuses a checks file that is not #377's
    rows = m.usable(allr)
    if len(rows) != len(allr):
        raise SystemExit(f"{len(allr) - len(rows)} checks without weather: the read dropped none")
    rates, pooled = spec["own_rates"], spec["pooled_rate"]
    p = {k: m.predict(spec["models"][k], rows, rates, pooled) for k in ("R2", "W")}
    rd = _j(READ)
    te = rows["season"].isin(m.READ_SEASONS).to_numpy()
    y = rows["y"].to_numpy()
    for k in ("R2", "W"):
        if abs(m.brier(p[k][te], y[te]) - rd["brier"][k]) > 1e-12:
            raise SystemExit(f"{k}: the 2025-26 Brier does not equal read.json's")
    fit_bytes = rows[rows["season"].isin(m.FIT_SEASONS)][["wqa_point", "sample_time", "y", "last", *m.WEATHER]].to_csv(index=False).encode()
    if hashlib.sha256(fit_bytes).hexdigest() != spec["fit_rows_sha256"]:
        raise SystemExit("fit rows differ from the frozen hash")

    import protocol as pr  # noqa: E402  (on the path model.py set)
    sites = pr.lake_sites(m.SITES_JSON).sort_values("name").reset_index(drop=True)
    with SPOTS.open() as f:
        listed = {r["id"] for r in csv.DictReader(f)}
    order = {wp: i for i, wp in enumerate(sites["wqa_point"])}
    rows = rows.assign(_s=rows["wqa_point"].map(order), _w=p["W"], _r=p["R2"]).sort_values(["_s", "sample_time"])
    r4 = lambda a: [round(float(v), DP) for v in a]   # noqa: E731
    r1 = lambda a: [round(float(v), 1) for v in a]    # noqa: E731
    doc = results()
    doc["inputs"] = {"checks_sha256": m.CHECKS_SHA, "weather_sha256": spec["weather_sha256"]}
    doc["lakes"] = [{"id": r.bw_id, "name": r.name, "water_body": r.water_body, "lat": round(float(r.lat), 4),
                     "lon": round(float(r.lon), 4), "spot": f"bw-{r.bw_id}" if f"bw-{r.bw_id}" in listed else None,
                     "own_rate": round(float(rates[r.wqa_point]), DP)} for r in sites.itertuples()]
    doc["checks"] = {
        "lake": [int(v) for v in rows["_s"]],
        "date": [str(d) for d in rows["date"]],
        "level": [int(v) for v in rows["level"]],
        "last": list(rows["last"]),
        "with_weather": r4(rows["_w"]), "without_weather": r4(rows["_r"]),
        "tmax": r1(rows["tmax"]), "wind": r1(rows["wind"]), "sun": r1(rows["sun"]),
    }
    doc["made"] = datetime.date.today().isoformat()
    doc["outcomes_to"] = max(doc["checks"]["date"])   # the last check the file holds, for the page's "Data as of"
    assert not any(np.isnan(v) for k in ("with_weather", "without_weather", "tmax", "wind", "sun") for v in doc["checks"][k])
    return doc


def check(doc: dict) -> list[str]:
    """What differs: a result figure, or the read rows' Brier from the file's own chances."""
    want = results()
    bad = [k for k in want if doc.get(k) != want[k]]
    c, rd = doc["checks"], _j(READ)
    seasons = set(doc["read_seasons"])
    idx = [i for i, d in enumerate(c["date"]) if int(d[:4]) in seasons]
    if len(idx) != rd["rows"]:
        bad.append("read rows")
    for k, name in (("with_weather", "W"), ("without_weather", "R2")):
        b = sum((c[k][i] - (c["level"][i] >= 1)) ** 2 for i in idx) / max(len(idx), 1)
        if abs(b - rd["brier"][name]) > 1e-4:
            bad.append(f"{k} brier")
    n = len(c["date"])
    if any(len(v) != n for v in c.values()) or not all(0 <= i < len(doc["lakes"]) for i in c["lake"]):
        bad.append("checks columns")
    return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["make", "check"])
    ap.add_argument("--checks", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.cmd == "check":
        bad = check(_j(OUT))
        print("ok" if not bad else f"differs: {bad}")
        sys.exit(1 if bad else 0)
    if not (a.checks and a.out):
        ap.error("make needs --checks and --out")
    d = make(a.checks, a.out)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(d, separators=(",", ":")) + "\n")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size} bytes, {len(d['checks']['date'])} checks at {len(d['lakes'])} lakes")
