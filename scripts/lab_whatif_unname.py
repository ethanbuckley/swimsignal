"""The what-if view's overflows without names (Ethan, 28 Nov 2026: Lab-only, overflows unnamed;
docs/WHATIF-LAB-PUBLISH-2026-11.md).

CATCH-SIM's export (scripts/lab_catch_sim.py) names each upstream overflow by the company's id and name. The published
what-if view shows them as "overflow A", "overflow B", ... instead. The order is fixed: the model's weight at the spot
in the build the export used (5 Nov 2026), largest first, and equal weights by the company's id, which is not shown.
That is the order the export already lists them in. Letters start again at A for each place.

Positions, weights, travel times and every figure stay as they are. The workspace exhibit names the same overflows
on its map, so this keeps names out of the scenario view; it does not make the overflows anonymous.

    uv run python scripts/lab_whatif_unname.py check    # fails if a what-if file names an overflow
    uv run python scripts/lab_whatif_unname.py apply    # rewrites committed files that still name one

lab_catch_sim.py calls `unname_place` before it writes, so a regenerated export is unnamed already.
"""

from __future__ import annotations

import json
import re
import string
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WHATIF = REPO / "prototypes" / "research-lab" / "workspace" / "whatif" / "data"
RULE = ("Shown as overflow A, B, ... in the order the export lists them: the model's weight at the spot in the 5 Nov 2026 "
        "build, largest first; equal weights by the company's id, which is not shown. Letters start at A for each place.")
DECISION = "Ethan, 28 Nov 2026: published in the Research Lab only, with overflows unnamed"
ID = re.compile(r"\b[A-Z]{3}\d{4,6}\b")   # a company's overflow id as the EA files give it (YWS00176, UUP00114)


def label(k: int) -> str:
    assert k < len(string.ascii_uppercase), "more overflows than letters"
    return string.ascii_uppercase[k]


def order(overflows: list[dict]) -> list[dict]:
    return sorted(overflows, key=lambda o: (-o["weight"], o["id"]))


def unname_place(doc: dict) -> dict:
    """One place's export with every overflow id and name replaced by its letter. Idempotent: a file already unnamed
    comes back unchanged."""
    if doc.get("unnamed"):
        return doc
    ovs = order(doc["overflows"])
    assert [o["id"] for o in ovs] == [o["id"] for o in doc["overflows"]], "the export's order is not the stated rule"
    to = {o["id"]: label(k) for k, o in enumerate(ovs)}
    names = {o["name"] for o in ovs}
    out = dict(doc)
    out["overflows"] = [{**o, "id": to[o["id"]], "name": f"overflow {to[o['id']]}"} for o in ovs]
    out["series"] = {y: {s: {to.get(k, k): v for k, v in by.items()} for s, by in sc.items()} for y, sc in doc["series"].items()}
    out["summary"] = [{**r, "removed": to.get(r["removed"], r["removed"])} for r in doc["summary"]]
    out["storm_levels"] = [{**r, "removed": to.get(r["removed"], r["removed"])} for r in doc["storm_levels"]]
    out["monotonicity"] = {**doc["monotonicity"], "non_monotone_ids": [to[i] for i in doc["monotonicity"]["non_monotone_ids"]]}
    out["unnamed"] = {"rule": RULE, "decided": DECISION}
    left = named(out, set(to), names)
    assert not left, f"{doc.get('place')}: still names {sorted(left)[:5]}"
    return out


def strings(o) -> list[str]:
    if isinstance(o, dict):
        return [s for k, v in o.items() for s in (k, *strings(v))]
    if isinstance(o, list):
        return [s for v in o for s in strings(v)]
    return [o] if isinstance(o, str) else []


def named(doc, ids: set[str] = frozenset(), names: set[str] = frozenset()) -> set[str]:
    """Every string in the file that is an overflow id or name: the given ones, or anything shaped like an id."""
    return {s for s in strings(doc) if s in ids or s in names or ID.search(s)}


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    idx = json.loads((WHATIF / "index.json").read_text())
    bad = []
    for p in idx["places"]:
        f = WHATIF / f"{p['id']}.json"
        doc = json.loads(f.read_text())
        if cmd == "apply" and not doc.get("unnamed"):
            doc = unname_place(doc)
            f.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n")
            print(f"{f.relative_to(REPO)}: unnamed {len(doc['overflows'])} overflows")
        if named(doc) or not doc.get("unnamed"):
            bad.append(f.name)
    if named(idx):
        bad.append("index.json")
    if bad:
        sys.exit(f"still named: {', '.join(bad)}")
    print("what-if files: no overflow id or name")


if __name__ == "__main__":
    main()
