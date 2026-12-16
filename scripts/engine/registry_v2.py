"""Write the engine registry's 16 Dec 2026 change (docs/ENGINE-SHADOW-TRIAL-2026-12.md): retire the f1 entries and
add production@2, climatology@2, recipe_om@1 and recipe_gfs@1 for features f2. Each new entry's sha256 is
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
doc["version"] = "1.1.0"
P.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
print("added", added)
