"""Fingerprint the shared inputs ml-combined-v3 reads (docs/ML-COMBINED-V3-2026-12.md, "Isolation").

    python scripts/ml_combined/v3_fingerprint.py > docs/ml-combined/v3/fingerprint_before.json

SHA-256 of every file in the sealed RIVER-UNSEEN store (the samples table and the built row files), the bench rows and
the frozen model files; and one hash over (path, size, modified time) of every file under the main checkout's
data/raw, data/processed and data/cache, and under the two scratch rain caches v3 clones from. Run before and after;
the two must match. Opens no file's contents beyond hashing it.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))

RAIN_SOURCES = [Path.home() / "dipcast-scratch" / "ml-v2-live-unseen" / "cache" / "rain",
                Path.home() / "dipcast-scratch" / "ml-combined-v2-live" / "cache" / "rain"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    import fingerprint as fp
    from bench import STORE
    store = fp.main_checkout().parent / "swimsignal-private" / "river-unseen"
    out = {"river_unseen_store": {p.name: sha(p) for p in sorted(store.glob("*.parquet"))},
           "bench_rows": {p: sha(STORE / f"{p}.parquet") for p in ("seen", "heldout")},
           "models": {n: sha(REPO / "data" / "processed" / n)
                      for n in ("ecoli_model.json", "ml_combined_v2_live.model.json")}}
    main = fp.main_checkout() / "data"
    out["main_data_tree"] = {k: dict(zip(("sha256", "files"), fp.tree_hash(main / k), strict=True))
                             for k in ("raw", "processed", "cache")}
    out["scratch_rain_sources"] = {str(d): dict(zip(("sha256", "files"), fp.tree_hash(d), strict=True))
                                   for d in RAIN_SOURCES}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
