"""Company tags against the overflows SwimSignal counts, at every listed spot that is an EA bathing water
(docs/BATHING-WATER-TAGS-AUDIT-2026-12.md). Reads only.

The tags are the `bathing_water` field of the EA's storm overflow annual returns (data/processed/annual_returns.parquet),
2023 to 2025. A field is mapped to bathing-water ids through the EA (England) and NRW (Wales) bathing-water registers by
exact name after normalising case, punctuation and "&" (norm). A field holding several names is split on ";", ",", "/",
"and" and "&", and adjacent pieces are joined again until every group is a register name (split). Three rewrites, and
only these: a trailing "*" is dropped; "Indirectly via X to Y" and "Indirectly to Y" are Y; a trailing "Beach" is dropped
when what is left is a register name. Nothing is matched by similarity.

What the model counts comes from the live site's data/upstream/<spot id>.json (fetch_live.py), as
dipcast.overflow_record.gather reads it. A spot with no such file counts no overflow (build_site.write_upstream writes
none when nothing is traced upstream).

    python scripts/bathing_water_tags/tags.py --live <fetched dir> --out <dir> [--processed <dir with annual_returns>]

Writes tag_map.json, unmapped_names.csv, per_spot.csv, a_cases.csv and b_cases.csv to --out.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import pandas as pd

YEARS = (2023, 2024, 2025)
HEAVY = 0.2        # "weighted heavily": the model's transport weight at least this
NEAR_M = 250.0     # a same-company overflow in our list this close to a tagged one is named beside it
NA_RAW = ("not applicable", "n/a", "na", "none", "", "not applicable to this asset", "nan", "0")
SEP = re.compile(r"\s*(?:;|,|/|\band\b|&)\s*", re.I)
INDIRECT = re.compile(r"^indirectly (?:to|via .*? to) (.+)$")


def norm(s) -> str:
    s = str(s).lower().replace("&", " and ").rstrip("*")
    s = re.sub(r"[.'’()\-/,;*]", " ", s)
    s = re.sub(r"\bsaint\b", "st", s)
    return re.sub(r"\s+", " ", s).strip()


NA = {norm(x) for x in NA_RAW}


def register(raw: Path, wales: Path | None) -> dict[str, tuple[str, str]]:
    """{normalised name: (EA/NRW id, name)} from the EA register as data/raw holds it (coastal_catalogue.json and
    bathing_waters_inland.json, both from environment.data.gov.uk/doc/bathing-water.json) and NRW's."""
    reg: dict[str, tuple[str, str]] = {}
    for it in json.loads((raw / "coastal_catalogue.json").read_text())["items"]:
        reg[norm(it["name"]["_value"])] = (it["eubwidNotation"], it["name"]["_value"])
    for it in json.loads((raw / "bathing_waters_inland.json").read_text()):
        reg[norm(it["name"])] = (it["id"], it["name"])
    if wales is not None and wales.exists():
        for it in json.loads(wales.read_text())["site_items"]:
            reg.setdefault(norm(it["name"]["_value"]), (it["eubwidNotation"], it["name"]["_value"]))
    return reg


def lookup(text: str, reg: dict):
    k = norm(text)
    m = INDIRECT.match(k)
    if m:
        k = m[1]
    if k in reg:
        return reg[k]
    if k.endswith(" beach") and k[:-6] in reg:
        return reg[k[:-6]]
    return None


def split(field: str, reg: dict) -> tuple[list[str], list[str]]:
    """(ids, pieces left over): the grouping of the field's pieces into register names that covers the most pieces.
    A group is the field's own text from its first piece to its last, separators included."""
    hit = lookup(field, reg)
    if hit:
        return [hit[0]], []
    bounds, pos = [], 0
    for m in SEP.finditer(field):
        if field[pos:m.start()].strip():
            bounds.append((pos, m.start()))
        pos = m.end()
    if field[pos:].strip():
        bounds.append((pos, len(field)))
    n = len(bounds)
    best: list = [None] * (n + 1)
    best[n] = (0, [], [])
    for i in range(n - 1, -1, -1):
        cov, ids, left = best[i + 1]
        cand = (cov, ids, [field[bounds[i][0]:bounds[i][1]].strip()] + left)
        for j in range(i + 1, n + 1):
            hit = lookup(field[bounds[i][0]:bounds[j - 1][1]], reg)
            if hit:
                c2, ids2, left2 = best[j]
                if c2 + (j - i) > cand[0]:
                    cand = (c2 + (j - i), [hit[0]] + ids2, left2)
        best[i] = cand
    return best[0][1], best[0][2]


def km(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def is_tag(x) -> bool:
    return isinstance(x, str) and norm(x) not in NA


def main() -> None:
    from dipcast import config
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", type=Path, required=True, help="fetch_live.py's folder: spots.json and upstream/")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--processed", type=Path, default=config.PROCESSED, help="holds annual_returns.parquet (read only)")
    ap.add_argument("--raw", type=Path, default=config.RAW, help="holds the EA register files")
    ap.add_argument("--wales", type=Path, default=None, help="wales_bathing_waters.json (NRW register)")
    a = ap.parse_args()
    reg = register(a.raw, a.wales or a.raw / "wales_bathing_waters.json")
    ar = pd.read_parquet(a.processed / "annual_returns.parquet")
    win = ar[ar["year"].isin(YEARS)]

    fields = sorted({str(x) for x in win["bathing_water"] if is_tag(x)})
    tag_map, unmapped = {}, []
    for f in fields:
        ids, left = split(f, reg)
        tag_map[f] = {"ids": ids, "left": left}
        if left:
            rows = win[win["bathing_water"] == f]
            unmapped.append({"field": f, "not_mapped": "; ".join(left), "rows": len(rows),
                             "companies": ", ".join(sorted(rows["company"].unique())),
                             "years": ", ".join(str(y) for y in sorted(rows["year"].unique()))})
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "tag_map.json").write_text(json.dumps(tag_map, indent=1, ensure_ascii=False))
    pd.DataFrame(unmapped).to_csv(a.out / "unmapped_names.csv", index=False)

    tagged: dict[str, dict[str, set]] = {}      # bathing water id -> overflow id -> years
    field_of: dict[tuple[str, int], str] = {}
    for r in win.itertuples():
        if not is_tag(r.bathing_water):
            continue
        field_of[(r.site_id, int(r.year))] = str(r.bathing_water)
        for bw in tag_map[str(r.bathing_water)]["ids"]:
            tagged.setdefault(bw, {}).setdefault(r.site_id, set()).add(int(r.year))
    last = ar.sort_values("year").drop_duplicates("site_id", keep="last").set_index("site_id")
    spills = ar.pivot_table(index="site_id", columns="year", values="spills", aggfunc="last")
    sp = lambda oid, y: (None if oid not in spills.index or y not in spills.columns or pd.isna(spills.at[oid, y])
                         else int(spills.at[oid, y]))
    spots = {s["id"]: s for s in json.loads((a.live / "spots.json").read_text())["spots"] if s["id"].startswith("bw-")}
    points = json.loads((a.raw / "bathing_water_points.json").read_text())["england"]

    per, a_rows, b_rows = [], [], []
    for sid, s in spots.items():
        bw = sid.removeprefix("bw-")
        f = a.live / "upstream" / f"{sid}.json"
        counted = {o["site_id"]: o for o in json.loads(f.read_text())["overflows"]} if f.exists() else {}
        tags = tagged.get(bw, {})
        per.append({"spot": sid, "name": s["name"], "kind": s["kind"], "upstream_file": f.exists(),
                    "counted": len(counted), "heavy": sum((o["weight"] or 0) >= HEAVY for o in counted.values()),
                    "tagged": len(tags), "tagged_and_counted": sum((counted.get(t, {}).get("weight") or 0) > 0 for t in tags),
                    "a_cases": 0, "b_cases": 0})
        plat, plon = points[bw]
        for oid, yrs in sorted(tags.items()):
            o = counted.get(oid)
            if o is not None and (o.get("weight") or 0) > 0:
                continue
            L = last.loc[oid] if oid in last.index else None
            lat, lon = (L["lat"], L["lon"]) if L is not None else (None, None)
            near = [f"{c['site_id']} {km(lat, lon, c['lat'], c['lon']) * 1000:.0f} m, weight {c['weight']}"
                    for c in counted.values()
                    if lat is not None and not pd.isna(lat) and c.get("lat") is not None and L is not None
                    and c["company"] == L["company"] and km(lat, lon, c["lat"], c["lon"]) * 1000 <= NEAR_M]
            a_rows.append({
                "spot": sid, "spot_name": s["name"], "site_id": oid,
                "site_name": None if L is None else L["site_name"], "company": None if L is None else L["company"],
                "years_tagged": ",".join(map(str, sorted(yrs))),
                "tag_text": " | ".join(sorted({field_of[(oid, y)] for y in yrs})),
                "other_years": " | ".join(f"{y}: {field_of.get((oid, y), '(no tag)')}" for y in YEARS if y not in yrs),
                "receiving_water": None if L is None else L["receiving_water"],
                "wfd_waterbody": None if L is None else L["wfd_waterbody_name"],
                "spills_2024": sp(oid, 2024), "spills_2025": sp(oid, 2025),
                "straight_km_to_sampling_point": None if lat is None or pd.isna(lat) else round(km(lat, lon, plat, plon), 2),
                "ours": "weight 0" if o is not None else "not counted",
                "same_company_within_250m_in_our_list": "; ".join(near)})
            per[-1]["a_cases"] += 1
        for oid, o in counted.items():
            if (o["weight"] or 0) < HEAVY or oid in tags:
                continue
            b_rows.append({
                "spot": sid, "spot_name": s["name"], "site_id": oid, "site_name": o["site_name"], "company": o["company"],
                "receiving_water": o["receiving_watercourse"], "weight": o["weight"],
                "km_along_water": round((o["distance_km"] or 0) + (o["lake_distance_km"] or 0), 1),
                "in_returns_2021_25": oid in last.index,
                **{f"tag_{y}": field_of.get((oid, y)) for y in YEARS},
                "spills_2024": sp(oid, 2024), "spills_2025": sp(oid, 2025)})
            per[-1]["b_cases"] += 1
    whole = {"spills_2024": "Int64", "spills_2025": "Int64"}
    pd.DataFrame(per).to_csv(a.out / "per_spot.csv", index=False)
    pd.DataFrame(a_rows).astype(whole).to_csv(a.out / "a_cases.csv", index=False)
    (pd.DataFrame(b_rows).astype(whole).sort_values(["spot", "weight"], ascending=[True, False])
     .to_csv(a.out / "b_cases.csv", index=False))
    print(f"register names {len(reg)}; tag texts {len(fields)}, {len(unmapped)} with a name not mapped; "
          f"spots {len(per)}, with a file {sum(p['upstream_file'] for p in per)}, tagged {sum(p['tagged'] > 0 for p in per)}; "
          f"tagged overflows {sum(p['tagged'] for p in per)}, counted {sum(p['tagged_and_counted'] for p in per)}; "
          f"(a) {len(a_rows)}, (b) {len(b_rows)}")


if __name__ == "__main__":
    main()
