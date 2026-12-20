"""SPILL-CHANGE steps (docs/SPILL-CHANGE-2026-12.md): develop, freeze, heldout, places.

Reads data/processed/annual_returns.parquet and data/research/overflow_ledger.v1.json; writes only to the paths given.
Imports nothing from dipcast. Target year 2025 is refused except by `heldout` (frozen file and code hash checked) and
by `places` once the held-out result exists.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import importlib.util  # noqa: E402


def _core():
    """core.py by its path under a name of its own: other scripts' tests also have a module called `core`."""
    name = "spill_change_core"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent / "core.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


core = _core()

ROOT = Path(__file__).resolve().parents[2]
RETURNS = ROOT / "data" / "processed" / "annual_returns.parquet"
LEDGER = ROOT / "data" / "research" / "overflow_ledger.v1.json"
CORE = Path(core.__file__)
FROZEN = ROOT / "data" / "research" / "spill_change_frozen.v1.json"
HELDOUT_OUT = ROOT / "docs" / "SPILL-CHANGE-2026-12-heldout.json"
CHECKS_GRID = core.GRID


class Refused(RuntimeError):
    pass


def load() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    raw = pd.read_parquet(RETURNS)
    c, info = core.clean(raw)
    return raw, c, info


def guard_year(target: int, allow_heldout: bool = False) -> None:
    if target >= core.HELDOUT and not allow_heldout:
        raise Refused(f"target {target} is held out; only the heldout step may score it")


def ledger_places() -> list[dict]:
    L = json.loads(LEDGER.read_text())
    ov = L["overflows"]
    spots = L["spots"]
    up: dict[int, list[str]] = {}
    for sid, links in zip(ov["site_id"], ov["links"]):
        for spot_ix, weight, km in links:
            up.setdefault(int(spot_ix), []).append(sid)
    return [{"ix": i, "id": s["id"], "name": s["name"], "kind": s.get("kind"), "area": s.get("area"),
             "upstream": sorted(up.get(i, []))} for i, s in enumerate(spots)]


def score_models(p: pd.DataFrame, settings: dict, ks: dict | None = None) -> dict:
    """Expected counts under the three models; deviance, log MAE and, given ks, 80% coverage."""
    out = {}
    for name in core.MODELS:
        e = core.expect(p, name, settings.get("r_km"), settings.get("m"))
        d = core.deviance(p["o"].to_numpy(), e)
        row = {"mean_deviance": float(d.mean()),
               "mae_log1p": float(np.abs(np.log1p(p["o"]) - np.log1p(e)).mean()), "e": e, "d": d}
        if ks:
            lo, hi = core.interval(e, ks[name])
            row["cover80"] = float(((p["o"] >= lo) & (p["o"] <= hi)).mean())
            lo95, hi95 = core.interval(e, ks[name], 0.025, 0.975)
            row["outside95"] = float(((p["o"] < lo95) | (p["o"] > hi95)).mean())
        out[name] = row
    return out


def place_check(p: pd.DataFrame, places: list[dict], settings: dict, k: float, model: str = "C") -> list[dict]:
    rows = []
    for pl in places:
        ix, mask = core.place_rows(p, pl["upstream"])
        if len(ix) < core.MIN_PLACE:
            continue
        e = core.expect(p, model, settings.get("r_km"), settings.get("m"), rows=ix, exclude=mask)
        lo, hi = core.place_sum(e, k)
        o = float(p["o"].to_numpy()[ix].sum())
        rows.append({"id": pl["id"], "n": int(len(ix)), "observed": o, "expected": float(e.sum()), "low80": lo,
                     "high80": hi, "inside": bool(lo <= o <= hi)})
    return rows


def a1(p: pd.DataFrame, e: np.ndarray, kb: list[float], places: list[dict], settings: dict) -> dict:
    """Amendment A1: the C model's 80% coverage with one k per band of the expectation, overall, by company and by place."""
    lo, hi = core.interval_bands(e, kb)
    o = p["o"].to_numpy()
    inside = (o >= lo) & (o <= hi)
    comp = {c: {"n": int(len(ix)), "cover80": float(inside[ix].mean())} for c, ix in p.groupby("company").indices.items()}
    pr = []
    for pl in places:
        ix, mask = core.place_rows(p, pl["upstream"])
        if len(ix) < core.MIN_PLACE:
            continue
        ep = core.expect(p, "C", settings["r_km"], settings["m"], rows=ix, exclude=mask)
        plo, phi = core.place_sum_bands(ep, kb)
        pr.append(plo <= o[ix].sum() <= phi)
    return {"cover80": float(inside.mean()), "by_company": comp, "places_n": len(pr),
            "places_inside80": float(np.mean(pr)) if pr else None}


def develop(args) -> None:
    raw, c, info = load()
    panels = {t: core.panel(c, t) for t in core.DEV_TARGETS}
    for t in panels:
        guard_year(t)
    res = {"step": "develop", "targets": list(core.DEV_TARGETS), "cleaning": info,
           "scored": {str(t): int(len(p)) for t, p in panels.items()}, "grid": []}
    for r, m in core.GRID:
        dev = {}
        for t, p in panels.items():
            e = core.expect(p, "C", r, m)
            dev[str(t)] = float(core.deviance(p["o"].to_numpy(), e).mean())
        pooled = float(np.average(list(dev.values()), weights=[len(panels[int(t)]) for t in dev]))
        res["grid"].append({"r_km": r, "m": m, "mean_deviance_by_year": dev, "pooled": pooled})
    best = min(res["grid"], key=lambda g: g["pooled"])
    settings = {"r_km": best["r_km"], "m": best["m"]}
    pooled = pd.concat(panels.values())
    ks = {}
    for name in core.MODELS:
        o = np.concatenate([p["o"].to_numpy() for p in panels.values()])
        e = np.concatenate([core.expect(p, name, settings["r_km"], settings["m"]) for p in panels.values()])
        ks[name] = core.fit_k(o, e)
    res["chosen"] = settings
    res["k"] = ks
    oc = np.concatenate([p["o"].to_numpy() for p in panels.values()])
    ec = np.concatenate([core.expect(p, "C", settings["r_km"], settings["m"]) for p in panels.values()])
    res["k_bands_C"] = core.fit_k_bands(oc, ec)   # amendment A1
    res["by_year"] = {}
    places = ledger_places()
    for t, p in panels.items():
        sc = score_models(p, settings, ks)
        cl = core.clusters(p)
        res["by_year"][str(t)] = {
            **{n: {k2: v for k2, v in sc[n].items() if k2 not in ("e", "d")} for n in core.MODELS},
            "C_vs_R1": core.boot_rel_diff(sc["C"]["d"], sc["R1"]["d"], cl),
            "C_vs_R0": core.boot_rel_diff(sc["C"]["d"], sc["R0"]["d"], cl),
            "R1_vs_R0": core.boot_rel_diff(sc["R1"]["d"], sc["R0"]["d"], cl),
            "places": (lambda pr: {"n": len(pr), "inside80": float(np.mean([x["inside"] for x in pr])) if pr else None})(
                place_check(p, places, settings, ks["C"])),
            "A1": a1(p, sc["C"]["e"], res["k_bands_C"], places, settings)}
    del pooled
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "dev.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("scored", "chosen", "k")}, indent=1))
    for g in res["grid"]:
        print(g)
    for t, v in res["by_year"].items():
        print(t, {n: (round(v[n]["mean_deviance"], 3), round(v[n]["cover80"], 3)) for n in core.MODELS},
              "C-R1", {k2: round(x, 4) for k2, x in v["C_vs_R1"].items() if k2 in ("estimate", "low", "high")},
              "places", v["places"])


def freeze(args) -> None:
    dev = json.loads(Path(args.dev).read_text())
    frozen = {"schema": "swimsignal.spill-change-frozen", "version": "1.0", "project": "SPILL-CHANGE",
              "statement": "docs/SPILL-CHANGE-2026-12.md", "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "settings": dev["chosen"], "k": dev["k"], "k_bands_C": dev["k_bands_C"], "k_band_edges": list(core.K_BINS), "pseudo_count": core.PSEUDO, "usable_pct": core.USABLE_PCT,
              "core_sha256": core.file_sha256(CORE),
              "inputs": {"annual_returns.parquet": core.file_sha256(RETURNS), "overflow_ledger.v1.json": core.file_sha256(LEDGER)},
              "development": {"targets": dev["targets"], "grid": dev["grid"]}}
    FROZEN.write_text(json.dumps(frozen, indent=1) + "\n")
    FROZEN.with_suffix(".json.sha256").write_text(core.file_sha256(FROZEN) + "  " + FROZEN.name + "\n")
    print("frozen", FROZEN, core.file_sha256(FROZEN))


def load_frozen() -> dict:
    want = FROZEN.with_suffix(".json.sha256").read_text().split()[0]
    if core.file_sha256(FROZEN) != want:
        raise Refused("frozen file does not match its committed sha256")
    fz = json.loads(FROZEN.read_text())
    if core.file_sha256(CORE) != fz["core_sha256"]:
        raise Refused("core.py has changed since the freeze")
    for name, h in fz["inputs"].items():
        path = RETURNS if name.startswith("annual") else LEDGER
        if core.file_sha256(path) != h:
            raise Refused(f"input {name} has changed since the freeze")
    return fz


def by_company(p: pd.DataFrame, sc: dict, ks: dict) -> dict:
    out = {}
    lo, hi = core.interval(sc["C"]["e"], ks["C"])
    inside = (p["o"].to_numpy() >= lo) & (p["o"].to_numpy() <= hi)
    for comp, ix in p.groupby("company").indices.items():
        out[comp] = {"n": int(len(ix)), **{f"dev_{n}": float(sc[n]["d"][ix].mean()) for n in core.MODELS},
                     "C_cover80": float(inside[ix].mean())}
    return out


def heldout(args) -> None:
    if HELDOUT_OUT.exists():
        raise Refused(f"{HELDOUT_OUT.name} exists: the held-out year has been read")
    fz = load_frozen()
    settings, ks = fz["settings"], fz["k"]
    raw, c, info = load()
    p = core.panel(c, core.HELDOUT)
    sc = score_models(p, settings, ks)
    cl = core.clusters(p)
    pr = place_check(p, ledger_places(), settings, ks["C"])
    hours = {}
    for n in core.MODELS:
        eh = core.expect(p, n, settings["r_km"], settings["m"], col="o_h", bcol="b_h")
        hours[n] = float(np.abs(np.log1p(p["o_h"]) - np.log1p(eh)).mean())
    res = {"step": "heldout", "read_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "target": core.HELDOUT,
           "frozen_sha256": core.file_sha256(FROZEN), "cleaning": info, "scored": int(len(p)),
           "models": {n: {k2: v for k2, v in sc[n].items() if k2 not in ("e", "d")} for n in core.MODELS},
           "C_vs_R1": core.boot_rel_diff(sc["C"]["d"], sc["R1"]["d"], cl),
           "C_vs_R0": core.boot_rel_diff(sc["C"]["d"], sc["R0"]["d"], cl),
           "R1_vs_R0": core.boot_rel_diff(sc["R1"]["d"], sc["R0"]["d"], cl),
           "by_company": by_company(p, sc, ks),
           "places": {"n": len(pr), "inside80": float(np.mean([x["inside"] for x in pr])), "rows": pr},
           "hours_mae_log1p": hours,
           "A1": a1(p, sc["C"]["e"], fz["k_bands_C"], ledger_places(), settings)}
    b = res
    res["conditions"] = {
        "1_C_beats_R1": bool(b["C_vs_R1"]["estimate"] <= -0.05 and b["C_vs_R1"]["high"] < 0),
        "2_C_beats_R0": bool(b["C_vs_R0"]["high"] < 0),
        "3_intervals": bool(0.75 <= b["models"]["C"]["cover80"] <= 0.85
                            and all(v["C_cover80"] >= 0.70 for v in b["by_company"].values() if v["n"] >= 100)),
        "4_places": bool(0.65 <= b["places"]["inside80"] <= 0.90),
        "3a_intervals_A1": bool(0.75 <= b["A1"]["cover80"] <= 0.85
                                and all(v["cover80"] >= 0.70 for v in b["A1"]["by_company"].values() if v["n"] >= 100)),
        "4a_places_A1": bool(b["A1"]["places_inside80"] is not None and 0.65 <= b["A1"]["places_inside80"] <= 0.90)}
    HELDOUT_OUT.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "places"}, indent=1))
    print("places", res["places"]["n"], res["places"]["inside80"])


# ---- the place file for the prototype (after the held-out read) ----

WHY = {"no_row": "not in the annual returns", "no_data": "no spill count reported for {y}",
       "ambiguous": "two conflicting rows for {y}", "monitor": "monitor worked {pct:.0f}% of {y}, under 90%",
       "no_position": "no position in {y}"}


def reason(cl: pd.DataFrame, amb: set, sid: str, target: int) -> str | None:
    rows = cl[cl["site_id"] == sid].set_index("year")
    for y in (target - 2, target - 1, target):
        if (sid, y) in amb:
            return WHY["ambiguous"].format(y=y)
        if y not in rows.index:
            return WHY["no_data"].format(y=y)
        pct = rows.loc[y, "edm_operational_pct"]
        if not (pct >= core.USABLE_PCT):
            return WHY["monitor"].format(pct=0 if pd.isna(pct) else pct, y=y)
    if pd.isna(rows.loc[target, "ngr_easting"]):
        return WHY["no_position"].format(y=target)
    return None


def word(o: float, lo: float, hi: float) -> str:
    if o < lo:
        return "fewer"
    if o > hi:
        return "more"
    return "within"


def places_file(args) -> None:
    if not HELDOUT_OUT.exists():
        raise Refused("read the held-out year first")
    fz = load_frozen()
    held = json.loads(HELDOUT_OUT.read_text())
    cond = held["conditions"]
    model = "C" if cond["1_C_beats_R1"] and cond["2_C_beats_R0"] else "R1"
    if cond["3_intervals"] and cond["4_places"]:
        ranged = "single k"
    elif cond["3a_intervals_A1"] and cond["4a_places_A1"] and model == "C":
        ranged = "A1 banded k"
    else:
        ranged = None
    s, ks = fz["settings"], fz["k"]
    raw, c, info = load()
    amb = core.ambiguous_pairs(raw)
    known = set(raw["site_id"].dropna())
    names = (c.sort_values("year").groupby("site_id")[["site_name", "company"]].last())
    years = (2023, 2024, 2025)
    panels = {t: core.panel(c, t) for t in years}
    out_places = []
    for pl in ledger_places():
        if not pl["upstream"]:
            continue
        entry = {"id": pl["id"], "name": pl["name"], "kind": pl["kind"], "area": pl["area"],
                 "overflows_upstream": len(pl["upstream"]), "years": {}}
        for t in years:
            p = panels[t]
            ix, mask = core.place_rows(p, pl["upstream"])
            rows = []
            if len(ix):
                e = core.expect(p, model, s["r_km"], s["m"], rows=ix, exclude=mask)
                lo, hi = (core.interval_bands(e, fz["k_bands_C"]) if ranged == "A1 banded k"
                          else core.interval(e, ks[model]))
                for j, i in enumerate(ix):
                    sid = p.index[i]
                    rows.append({"site_id": sid, "name": names.loc[sid, "site_name"] if sid in names.index else None,
                                 "observed": float(p["o"].iat[i]), "base_mean": float(p["b"].iat[i] / 2),
                                 "expected": round(float(e[j]), 2),
                                 **({"low80": float(lo[j]), "high80": float(hi[j])} if ranged else {})})
            excluded = []
            for sid in pl["upstream"]:
                if sid in p.index:
                    continue
                why = WHY["no_row"] if sid not in known else reason(c, amb, sid, t)
                excluded.append({"site_id": sid, "name": names.loc[sid, "site_name"] if sid in names.index else None,
                                 "why": why or "not scored"})
            y = {"base_years": [t - 2, t - 1], "scored": len(rows), "excluded": excluded,
                 "role": "held out, read once" if t == core.HELDOUT else "development (fitted)",
                 "overflows": sorted(rows, key=lambda r: -r["observed"])}
            if len(rows) >= core.MIN_PLACE:
                O = sum(r["observed"] for r in rows)
                E = float(e.sum())
                y.update({"observed": O, "base_mean": sum(r["base_mean"] for r in rows), "expected": round(E, 1)})
                if ranged:
                    plo, phi = (core.place_sum_bands(e, fz["k_bands_C"]) if ranged == "A1 banded k"
                                else core.place_sum(e, ks[model]))
                    y.update({"low80": plo, "high80": phi, "word": word(O, plo, phi)})
            entry["years"][str(t)] = y
        out_places.append(entry)
    doc = {"schema": "swimsignal.spill-change", "version": "1.0", "project": "SPILL-CHANGE",
           "stage": "internal prototype: development and one held-out year, not on any public page",
           "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "statement": "docs/SPILL-CHANGE-2026-12.md", "frozen_sha256": core.file_sha256(FROZEN),
           "model": model, "settings": s, "k": ks[model], "k_bands_C": fz["k_bands_C"], "ranges_shown": ranged, "conditions": cond,
           "claim": ("Counted spills (the EA's 12/24-hour count) that companies reported for the monitored overflows "
                     "upstream of a place, beside the count expected from their own previous two years and "
                     + ("how nearby overflows changed in the same year. " if model == "C" else
                        "how the same company's other monitored overflows changed in the same year. ")
                     + "That change carries everything those overflows shared that year, not weather alone, and does "
                       "not say why a count changed. A hindcast of a past year, not a forecast."),
           "not_claimed": ["that the water was cleaner or safe to swim in", "that any overflow broke a permit",
                           "why a count changed (an upgrade, a broken monitor, a changed counting method, or chance)",
                           "anything about overflows without a working monitor, or about farm or road runoff"],
           "sources": [{"name": "Environment Agency, Event Duration Monitoring annual returns 2021-2025",
                        "file": "data/processed/annual_returns.parquet", "sha256": fz["inputs"]["annual_returns.parquet"],
                        "licence": "Open Government Licence v3.0",
                        "service": "edm_annual_returns_all_years_public (EA ArcGIS)",
                        "latest_year": 2025, "period": "calendar years; a year's returns are published the following spring"},
                       {"name": "SwimSignal overflow ledger v1 (which overflows are upstream of a place)",
                        "file": "data/research/overflow_ledger.v1.json", "sha256": fz["inputs"]["overflow_ledger.v1.json"],
                        "generated_at": json.loads(LEDGER.read_text())["generated_at"],
                        "attribution": "Contains OS data (c) Crown copyright and database right 2026 (OS Open Rivers, OGL v3.0)"}],
           "places": out_places}
    Path(args.out).write_text(json.dumps(doc, separators=(",", ":"), default=float) + "\n")
    print("places", len(out_places), "model", model, "ranges", ranged)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("develop"); d.add_argument("--out", required=True); d.set_defaults(fn=develop)
    f = sub.add_parser("freeze"); f.add_argument("--dev", required=True); f.set_defaults(fn=freeze)
    h = sub.add_parser("heldout"); h.set_defaults(fn=heldout)
    pf = sub.add_parser("places"); pf.add_argument("--out", required=True); pf.set_defaults(fn=places_file)
    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except Refused as e:
        print("refused:", e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
