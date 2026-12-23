#!/usr/bin/env python3
"""A stand-in for the `gh` commands scripts/sea_temp_upload.sh and scripts/state_polls_upload.sh use,
for tests/test_release_publish.py and tests/test_state_polls.py.

The release is a JSON file (FAKE_GH_STATE): {"assets": [{"id", "name", "data"}], "next_id", "log": [names after each
call]}. FAKE_GH_PLAN maps an operation (list, upload, download, rename, delete) to outcomes taken one per call: "fail" (nothing
done, exit 1), "reset" (done on the server, then exit 1, as a dropped connection after GitHub acted), "ok"."""

import json
import os
import sys
from pathlib import Path

state_path = Path(os.environ["FAKE_GH_STATE"])
st = json.loads(state_path.read_text())
plan = st.setdefault("plan", json.loads(os.environ.get("FAKE_GH_PLAN", "{}")))
args = sys.argv[1:]


def outcome(op):
    q = plan.get(op) or []
    return q.pop(0) if q else "ok"


def finish(result, out=""):
    st["log"].append(sorted(a["name"] for a in st["assets"]))
    state_path.write_text(json.dumps(st))
    if result in ("fail", "reset"):
        print(f"fake gh: {result}", file=sys.stderr)
        sys.exit(1)
    if out:
        print(out)
    sys.exit(0)


def find(asset_id):
    return next((a for a in st["assets"] if str(a["id"]) == asset_id), None)


if args[:2] == ["release", "upload"]:
    path = Path(args[3])
    r = outcome("upload")
    if r != "fail":
        if any(a["name"] == path.name for a in st["assets"]):
            print("asset under the same name already exists", file=sys.stderr)
            sys.exit(1)
        st["assets"].append({"id": st["next_id"], "name": path.name, "data": path.read_text()})
        st["next_id"] += 1
    finish(r)
elif args[:2] == ["release", "download"]:
    name, folder = args[args.index("-p") + 1], Path(args[args.index("-D") + 1])
    r = outcome("download")
    if r == "ok":
        (folder / name).write_text(next(a["data"] for a in st["assets"] if a["name"] == name))
    finish(r)
elif args[0] == "api" and "-X" not in args:
    r = outcome("list")
    out = "\n".join(f'{a["id"]} {a["name"]}' for a in st["assets"])
    finish(r, "" if r != "ok" else out)
elif args[0] == "api" and args[1:3] == ["-X", "PATCH"]:
    a, new = find(args[3].rsplit("/", 1)[1]), args[args.index("-f") + 1].split("=", 1)[1]
    r = outcome("rename")
    if a is None or any(b["name"] == new for b in st["assets"]):
        print("422", file=sys.stderr)
        sys.exit(1)
    if r != "fail":
        a["name"] = new
    finish(r)
elif args[0] == "api" and args[1:3] == ["-X", "DELETE"]:
    a = find(args[3].rsplit("/", 1)[1])
    r = outcome("delete")
    if a is None:
        print("404", file=sys.stderr)
        sys.exit(1)
    if r != "fail":
        st["assets"].remove(a)
    finish(r)
else:
    print(f"fake gh: unknown command {args}", file=sys.stderr)
    sys.exit(2)
