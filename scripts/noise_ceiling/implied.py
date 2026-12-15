"""NOISE-CEILING, part 3: what correlation with the true day value an observed within-place Spearman implies, under
the main noise estimate (docs/NOISE-CEILING-2026-12.md). Reads the output of noise_ceiling.py and the EA row files.

    python scripts/noise_ceiling/implied.py <noise out.json> <out.json> <ea row parquet> ...
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noise_ceiling as nc  # noqa: E402


def main(noise_json: Path, out: Path, paths: list[Path]) -> dict:
    r = json.loads(noise_json.read_text())
    d = nc.prepare(nc.ea(paths))
    places = nc.within_place(d)
    rows_by_point = {pt: g["y"].to_numpy() for pt, g in d.groupby("point")}
    res = {"places": int(len(places)), "by_noise": {}}
    for name, v in (("main", r["noise_within_day"]["EA"]["all"]["var"]),
                    ("high (upper 95% over points, equal by point)", r["noise_within_day"]["EA"]["equal_by_point"]["ci95_points"][1])):
        rng = np.random.default_rng(nc.SEED)
        grid = {}
        for pr in (0.3, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7, 0.8, 0.9, 1.0):
            grid[f"{pr:.2f}"] = nc.simulate_ceiling(places, v, rng, sims=100, rows_by_point=rows_by_point, predictor_r=pr)
        res["by_noise"][name] = {"noise_var": v, "spearman_by_predictor_r": grid}
    out.write_text(json.dumps(res, indent=1) + "\n")
    return res


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]), Path(sys.argv[2]), [Path(a) for a in sys.argv[3:]]), indent=1))
