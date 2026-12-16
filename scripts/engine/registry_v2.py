"""Write the engine registry's 16 Dec 2026 change (docs/ENGINE-SHADOW-TRIAL-2026-12.md): retire the f1 entries and
add production@2, climatology@2, recipe_om@1 and recipe_gfs@1 for features f2; later the same day, the end-to-end
pair e2e_om@1 and gfs_e2e@1 (engine/exposure.py); then aifs_e2e@1 and mm4_e2e@1 (WX-CANDIDATES v1, engine/wx.py). Each new entry's sha256 is
models.content_sha over every field but sha256 and status. Run once; it refuses to add an entry twice."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from dipcast.engine import models  # noqa: E402

P = models.REGISTRY_PATH
doc = json.loads(P.read_text())
have = {(m["name"], m["version"]) for m in doc["models"]}
MODEL = "data/processed/ecoli_model.json"
SHA = "7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c"
RECIPE = ["exposure_risk", "lake", "target_day_ord"]
new = [
    dict(name="production", version="2", family="production", role="reference", cadence="hourly",
         required=["p_production"], optional=[], params={}, features_version="f2",
         provenance="The existing SwimSignal E. coli model's chance (forecast_points.p_ecoli), passed through "
                    "unchanged. As production@1, for features f2."),
    dict(name="climatology", version="2", family="climatology", role="baseline", cadence="daily",
         required=["base_rate"], optional=[], params={"sigma": 0.75}, features_version="f2",
         provenance="As climatology@1, for features f2. The chance is the stamped model's base rate; sigma is a "
                    "hand-set placeholder for the interval only, not fitted."),
    dict(name="recipe_om", version="1", family="ecoli_recipe", role="replica", cadence="hourly",
         required=["om_rain_48h", "om_rain_24h", *RECIPE], optional=[],
         params={"model_file": MODEL, "model_sha256": SHA, "rain": "om"}, features_version="f2",
         provenance="Production's frozen plain E. coli model (model/ecoli.py, the file at its sha256) with the build's "
                    "own Open-Meteo rain windows. A check, not a candidate: it should give production's p_ecoli_plain "
                    "back on every line (build.replica_check). Not fitted here."),
    dict(name="recipe_gfs", version="1", family="ecoli_recipe", role="candidate", cadence="hourly",
         required=["gfs_rain_48h", "gfs_rain_24h", *RECIPE], optional=[],
         params={"model_file": MODEL, "model_sha256": SHA, "rain": "gfs"}, features_version="f2",
         provenance="The same frozen model as recipe_om, with NOAA GFS rain (engine/gfs.py) in place of Open-Meteo's. "
                    "Nothing is fitted: recipe_gfs minus recipe_om is the weather provider's effect with the model "
                    "held fixed. GFS is free for commercial use (NOAA open data)."),
    dict(name="e2e_om", version="1", family="ecoli_recipe", role="replica", cadence="hourly",
         required=["om_rain_48h", "om_rain_24h", "exposure_om", "lake", "target_day_ord"], optional=[],
         params={"model_file": MODEL, "model_sha256": SHA, "rain": "om", "exposure": "exposure_om"},
         features_version="f2",
         provenance="Production end to end on the single Open-Meteo forecast: the spill model, lead calibration and "
                    "transport rerun at every upstream overflow (engine/exposure.py), then the frozen E. coli model on "
                    "the spot's Open-Meteo rain. No ensemble headline, so it is the like-for-like base for gfs_e2e. "
                    "Not fitted here."),
    dict(name="gfs_e2e", version="1", family="ecoli_recipe", role="candidate", cadence="hourly",
         required=["gfs_rain_48h", "gfs_rain_24h", "exposure_gfs", "lake", "target_day_ord"], optional=[],
         params={"model_file": MODEL, "model_sha256": SHA, "rain": "gfs", "exposure": "exposure_gfs"},
         features_version="f2",
         provenance="The same pipeline as e2e_om with NOAA GFS rain everywhere: at every upstream overflow (31 days "
                    "of past hours from the 6-hour chain, then the cycle's forecast) and at the bathing water. No "
                    "Open-Meteo value enters. gfs_e2e minus e2e_om is the weather provider's whole effect; "
                    "recipe_gfs minus recipe_om is its effect through the bathing water's own rain only."),
    *[dict(name=f"{arm}_e2e", version="1", family="ecoli_recipe", role="candidate", cadence="hourly",
           required=[f"{arm}_rain_48h", f"{arm}_rain_24h", f"exposure_{arm}", "lake", "target_day_ord"], optional=[],
           params={"model_file": MODEL, "model_sha256": SHA, "rain": arm, "exposure": f"exposure_{arm}"},
           features_version="f2",
           provenance=f"WX-CANDIDATES v1 arm {code}: {what} (engine/wx.py), end to end as gfs_e2e: the spill model at "
                      "every upstream overflow and the frozen E. coli model at the bathing water, hours before the run "
                      "from the GFS 6-hour chain. Agreed 16 Dec 2026 with the Galileo phase 2 and multi-model threads. "
                      "Not fitted here.")
      for arm, code, what in (("aifs", "C1", "ECMWF AIFS-single alone"),
                              ("mm4", "C2", "the equal-weight hourly mean of GFS 0.25, GEFS ensemble mean, IFS HRES "
                                            "and AIFS-single, all four required"))],
]
added = 0
for m in doc["models"]:
    if m.get("features_version") == "f1" and m.get("status") == "active":
        m["status"] = "retired"
for m in new:
    if (m["name"], m["version"]) in have:
        continue
    m["sha256"] = models.content_sha(m)
    m["status"] = "active"
    doc["models"].append(m)
    added += 1
doc["version"] = "1.3.0"
P.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
print("added", added)
