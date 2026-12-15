"""How often the forecast service's rain and ERA5-Land's give the same winter word on the same day
(docs/BEACH-WINTER-STATEMENT-2026-12.md, the build after "Both pass"). Rain only: no sample is read.

The word's cut-points come from ERA5-Land; a beach page's rain today comes from the forecast service. This compares
the two sources' 48 hours to 12:00 Europe/London on October to April days at the squares whose winter forecast
archive (Open-Meteo previous-runs, lead 0, the archive's latest value for each hour) is already on disk from
RIVER-WINTER-DAYS: inland squares, 2024 and 2025. Each square's thirds are made by beach_read.cutpoints from its own
ERA5-Land days, the beach word's rule. Development evidence about the input, not about E. coli.

    PYTHONPATH=src python scripts/beach_winter/source_check.py <lead file dir> <ERA5-Land cell dir> <out json>
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import beach_read as br  # noqa: E402


def lead0(leads: Path, key: str) -> pd.Series:
    h = pd.concat(pd.read_parquet(f) for f in sorted(leads.glob(f"leads_{key}_*.parquet")))
    h = h[h["lead"] == 0]
    return h.assign(time=pd.to_datetime(h["time"], utc=True).dt.tz_convert(br.TZ)).set_index("time")["precip_mm"].sort_index()


def main(leads: Path, era5: Path, out: Path) -> None:
    from dipcast.model.ecoli import rain_windows
    keys = sorted({m.group(1) for f in leads.glob("leads_*.parquet") if (m := re.match(r"leads_(-?[\d.]+_-?[\d.]+)_", f.name))})
    keys = [k for k in keys if any(era5.glob(f"archive_{k}_*.parquet"))]
    rows, per = [], {}
    for k in keys:
        a, b = (float(x) for x in k.split("_"))
        cut = br.cutpoints(era5, [(a, b)])[k]
        f = lead0(leads, k)
        days = pd.date_range(f.index.min().normalize(), f.index.max().normalize(), freq="D")
        days = days[days.month.isin(br.WINTER_MONTHS)]
        noon = pd.DatetimeIndex([d + pd.Timedelta(hours=12) for d in days])
        fc, _ = rain_windows(f, noon)
        e5, _ = rain_windows(br.hourly(era5, (a, b)), noon)
        fc, e5 = np.asarray(fc, dtype=float), np.asarray(e5, dtype=float)
        ok = np.isfinite(fc) & np.isfinite(e5)
        wf = np.array([br.word(x, cut) for x in fc[ok]])
        we = np.array([br.word(x, cut) for x in e5[ok]])
        per[k] = {"days": int(ok.sum()), "same_word": round(float((wf == we).mean()), 3),
                  "forecast_less_era5_mm_median": round(float(np.median(fc[ok] - e5[ok])), 2)}
        rows.append(pd.DataFrame({"square": k, "fc": fc[ok], "e5": e5[ok], "wf": wf, "we": we}))
    d = pd.concat(rows, ignore_index=True)
    tab = pd.crosstab(d["we"], d["wf"]).reindex(index=[-1.0, 0.0, 1.0], columns=[-1.0, 0.0, 1.0], fill_value=0)
    doc = {"what": __doc__.split("\n\n")[0].replace("\n", " "),
           "squares": len(per), "days": int(len(d)), "same_word": round(float((d["wf"] == d["we"]).mean()), 3),
           "opposite_word": round(float(((d["wf"] * d["we"]) == -1).mean()), 3),
           "share_more": {"forecast": round(float((d["wf"] == 1).mean()), 3), "era5_land": round(float((d["we"] == 1).mean()), 3)},
           "share_less": {"forecast": round(float((d["wf"] == -1).mean()), 3), "era5_land": round(float((d["we"] == -1).mean()), 3)},
           "forecast_less_era5_mm": {"median": round(float(np.median(d["fc"] - d["e5"])), 2),
                                     "mean": round(float(np.mean(d["fc"] - d["e5"])), 2)},
           "rank_correlation": round(float(d[["fc", "e5"]].rank().corr().iloc[0, 1]), 3),
           "words_era5_rows_by_forecast_columns": {str(int(i)): {str(int(j)): int(tab.loc[i, j]) for j in tab.columns} for i in tab.index},
           "per_square": per}
    out.write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps({k: v for k, v in doc.items() if k != "per_square"}, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
