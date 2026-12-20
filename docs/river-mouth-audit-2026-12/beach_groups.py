import csv
import json
import sys
from dipcast import coastal_spills
from dipcast.network.rivers import RiverNetwork
from dipcast.overflows import load_overflows
S = sys.argv[1]
net = RiverNetwork.load()
ov = load_overflows(net)
ids = {r["site_id"] for r in csv.DictReader(open(f"{S}/review/on_no_page_after.csv"))}
c = json.load(open(f"{S}/live/coastal.json"))
pts = json.load(open("data/raw/bathing_water_points.json"))["england"]
points = {s["id"]: tuple(pts[s["id"]]) for s in c["sites"] if s.get("id") in pts}
groups = coastal_spills.link(points, ov, net)
names = {s["id"]: s.get("name") for s in c["sites"]}
hit = {}
for sid, labels in groups.items():
    for i in ov.loc[labels, "site_id"]:
        if i in ids:
            hit.setdefault(i, []).append(names.get(sid) or sid)
print("beaches", len(points), "| of the 81 in some beach's group:", len(hit))
print(json.dumps(hit, indent=0)[:1500])
json.dump(hit, open(f"{S}/review/beach_groups_81.json", "w"), indent=1)
