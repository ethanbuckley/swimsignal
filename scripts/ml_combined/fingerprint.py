"""Fingerprint the shared inputs ML-COMBINED reads (docs/ML-COMBINED-2026-12.md, "Isolation").

    python scripts/ml_combined/fingerprint.py > out.json

SHA-256 of the bench rows, the production E. coli model files and every ERA5-Land cell-year file the candidate can
open; and one hash over (path, size, modified time) of every file under the main checkout's data/raw, data/processed
and data/cache, as the bench's record did. Run before and after; the two outputs must match. Reads only the bench
rows' input columns (site, position, season), never an outcome.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main_checkout() -> Path:
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=REPO,
                            capture_output=True, text=True, check=True).stdout.strip()
    return Path(common).parent


def tree_hash(root: Path) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    for d, _, files in sorted(os.walk(root)):
        for f in sorted(files):
            p = Path(d) / f
            try:
                st = p.stat()
            except OSError:
                continue
            h.update(f"{p.relative_to(root)}|{st.st_size}|{st.st_mtime_ns}\n".encode())
            n += 1
    return h.hexdigest(), n


def era5land_files() -> list[Path]:
    from bench import STORE
    from dipcast.ingest.rainfall import cell_key, grid_cell
    root = Path(os.environ.get("ML_COMBINED_ERA5LAND", Path.home() / "dipcast-scratch/era5land/cache/rain"))
    out = set()
    for part in ("seen", "heldout"):
        t = pq.read_table(STORE / f"{part}.parquet", columns=["lat", "lon", "season"]).to_pandas().drop_duplicates()
        for r in t.itertuples():
            a, b = grid_cell(float(r.lat), float(r.lon))
            out.add(root / f"archive_{cell_key(float(a), float(b))}_{int(r.season)}.parquet")
    return sorted(out)


def main() -> None:
    from bench import STORE
    res: dict = {"bench_rows": {p: sha(STORE / f"{p}.parquet") for p in ("seen", "heldout")},
                 "models": {n: sha(REPO / "data" / "processed" / n)
                            for n in ("ecoli_model.json", "ecoli_model_sm.json", "lead_calibration.json")}}
    files = era5land_files()
    h = hashlib.sha256()
    missing = []
    for p in files:
        if p.exists():
            h.update(f"{p.name}|{sha(p)}\n".encode())
        else:
            missing.append(p.name)
    res["era5land"] = {"files": len(files), "missing": missing, "sha256_of_hashes": h.hexdigest()}
    main = main_checkout() / "data"
    res["main_data_tree"] = {k: dict(zip(("sha256", "files"), tree_hash(main / k), strict=True))
                             for k in ("raw", "processed", "cache")}
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
