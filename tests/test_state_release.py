"""scripts/state_release.py: the build's state on the `state` release. A new copy is checked before the old one goes,
a database too large for one release file goes up in parts, and it comes back byte for byte. No network."""

import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sr = load("state_release", "scripts/state_release.py")
monitor = load("launch_monitor_state", "monitoring/launch_monitor.py")
DB, MAN = "dipcast.duckdb", "dipcast.duckdb.manifest.json"


@pytest.fixture(autouse=True)
def small_and_quick(monkeypatch):
    monkeypatch.setattr(sr, "PART_BYTES", 20_000)
    monkeypatch.setattr(sr, "WAIT", 0)


class Fake:
    """A release in memory. `plan[op]` gives one outcome per call: "fail" (nothing done), "reset" (done, then an
    error, as a dropped connection after GitHub acted), "half" (upload only: a cut file arrives), "ok"."""

    def __init__(self, files=None, limit=None):
        self.files, self.ids, self.plan, self.limit, self.had = {}, {}, {}, limit, []
        for n, b in (files or {}).items():
            self._put(n, b)

    def _put(self, name, data):
        assert name not in self.files, f"already exists: {name}"
        self.ids[name] = len(self.ids) + len(self.files) + 1
        self.files[name] = data

    def _next(self, op, name):
        q = self.plan.get((op, name)) or self.plan.get(op) or []
        return q.pop(0) if q else "ok"

    def assets(self):
        return {n: {"id": n, "name": n, "size": len(b), "digest": "sha256:" + hashlib.sha256(b).hexdigest()}
                for n, b in self.files.items()}

    def upload(self, path):
        r = self._next("upload", path.name)
        if r == "fail":
            raise OSError("upload failed")
        data = path.read_bytes()
        assert self.limit is None or len(data) <= self.limit, "over the release's file limit"
        self._put(path.name, data[:len(data) // 2] if r == "half" else data)
        if r in ("reset", "half"):
            raise OSError("connection reset")

    def rename(self, asset, name):
        r = self._next("rename", name)
        if r == "fail":
            raise OSError("rename failed")
        self._put(name, self.files.pop(asset["id"]))
        if r == "reset":
            raise OSError("connection reset")

    def delete(self, asset):
        if self._next("delete", asset["id"]) == "fail":
            raise OSError("delete failed")
        self.had.append(asset["id"])
        del self.files[asset["id"]]

    def fetch(self, asset, dest):
        dest.write_bytes(self.files[asset["id"]])


def make_db(path, n, extra=0):
    path.unlink(missing_ok=True)
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE forecast_overflows AS SELECT i, md5(i::VARCHAR) AS h FROM range(?) t(i)", [n])
    con.execute("CREATE TABLE forecast_points AS SELECT i FROM range(?) t(i)", [5 + extra])
    con.close()
    return path


def build(tmp_path, n=3000, extra=0):
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    make_db(state / DB, n, extra)
    (state / "live_history.parquet").write_bytes(f"polls {n}".encode())
    return [state / "live_history.parquet", state / DB]


def restored(rel, tmp_path, name="back"):
    out = tmp_path / name
    assert sr.main(["restore", str(out)], rel) == 0
    return out


def test_a_database_bigger_than_one_part_comes_back_byte_for_byte(tmp_path):
    files = build(tmp_path, n=20_000)
    rel = Fake(limit=20_000)
    assert sr.main(["publish", *map(str, files)], rel) == 0
    doc = json.loads(rel.files[MAN])
    assert len(doc["parts"]) > 2 and doc["tables"] == {"forecast_overflows": 20_000, "forecast_points": 5}
    assert DB not in rel.files and sr.FAILED not in rel.files
    out = restored(rel, tmp_path)
    for f in files:
        assert (out / f.name).read_bytes() == f.read_bytes()
    assert sorted(p.name for p in out.iterdir()) == [DB, "live_history.parquet"]


def test_the_single_file_from_before_is_compared_then_kept_under_another_name(tmp_path):
    old = make_db(tmp_path / "old.duckdb", 2000).read_bytes()
    rel = Fake({DB: old})
    assert restored(rel, tmp_path, "before").joinpath(DB).read_bytes() == old   # a cold cache before the first publish
    assert sr.main(["publish", *map(str, build(tmp_path))], rel) == 0
    assert rel.files[DB + sr.LEGACY] == old and DB not in rel.files
    assert (restored(rel, tmp_path) / DB).read_bytes() == (tmp_path / "state" / DB).read_bytes()


@pytest.mark.parametrize("n, extra", [(1999, 0), (3000, -1)])
def test_a_database_with_fewer_rows_in_any_table_is_refused(tmp_path, n, extra):
    rel = Fake({DB: make_db(tmp_path / "old.duckdb", 2000).read_bytes()})
    before = dict(rel.files)
    assert sr.main(["publish", str(build(tmp_path, n, extra)[1])], rel) == 1
    assert rel.files.pop(sr.FAILED) and rel.files == before


def test_refused_against_the_manifest_too(tmp_path):
    rel = Fake()
    assert sr.main(["publish", str(build(tmp_path, 3000)[1])], rel) == 0
    kept = dict(rel.files)
    assert sr.main(["publish", str(build(tmp_path, 2999)[1])], rel) == 1
    assert rel.files.pop(sr.FAILED) and rel.files == kept


def test_the_snapshot_before_stays_and_older_ones_go(tmp_path):
    rel = Fake()
    parts = []
    for n in (1000, 2000, 3000):
        assert sr.main(["publish", str(build(tmp_path, n)[1])], rel) == 0
        parts.append({p["name"] for p in json.loads(rel.files[MAN])["parts"]})
    assert {n for n in rel.files if sr.PART_RE.match(n)} == parts[1] | parts[2]
    assert {p["name"] for p in json.loads(rel.files[MAN + ".prev"])["parts"]} == parts[1]


@pytest.mark.parametrize("plan", [{"upload": ["fail"] * 9}, {"upload": ["half"] * 9},
                                  {("rename", MAN): ["fail"] * 3}, {("rename", MAN + ".prev"): ["fail"] * 3}])
def test_a_failed_publish_leaves_the_last_copy_and_says_so(tmp_path, plan):
    rel = Fake()
    assert sr.main(["publish", *map(str, build(tmp_path, 1000))], rel) == 0
    first = (tmp_path / "state" / DB).read_bytes()
    rel.plan = dict(plan)
    if "upload" in plan:   # the marker's own upload must still work
        rel.plan[("upload", sr.FAILED)] = ["ok"]
    assert sr.main(["publish", str(build(tmp_path, 2000)[1])], rel) == 1
    assert sr.FAILED in rel.files
    assert (restored(rel, tmp_path) / DB).read_bytes() == first
    rel.plan = {}
    assert sr.main(["publish", str(tmp_path / "state" / DB)], rel) == 0 and sr.FAILED not in rel.files
    assert (restored(rel, tmp_path, "after") / DB).read_bytes() == (tmp_path / "state" / DB).read_bytes()


def test_dropped_connections_after_github_acted_are_not_failures(tmp_path):
    rel = Fake()
    assert sr.main(["publish", str(build(tmp_path, 1000)[1])], rel) == 0
    rel.plan = {"upload": ["reset"] * 9, "rename": ["reset"] * 9}
    assert sr.main(["publish", str(build(tmp_path, 2000)[1])], rel) == 0
    assert sr.FAILED not in rel.files


def test_a_run_stopped_between_the_two_renames_still_restores(tmp_path):
    rel = Fake()
    files = build(tmp_path)
    assert sr.main(["publish", *map(str, files)], rel) == 0
    for n in (MAN, "live_history.parquet"):
        rel.files[n + ".prev"] = rel.files.pop(n)
    out = restored(rel, tmp_path)
    assert all((out / f.name).read_bytes() == f.read_bytes() for f in files)


def test_the_first_failure_stops_the_files_after_it(tmp_path):
    rel = Fake({"live_history.parquet": b"old"})
    rel.plan = {("upload", "live_history.parquet.next"): ["fail"] * 3}
    assert sr.main(["publish", *map(str, build(tmp_path))], rel) == 1
    assert rel.files["live_history.parquet"] == b"old" and MAN not in rel.files


def test_a_damaged_part_is_not_restored(tmp_path):
    rel = Fake()
    assert sr.main(["publish", str(build(tmp_path)[1])], rel) == 0
    part = next(n for n in rel.files if sr.PART_RE.match(n))
    rel.files[part] = rel.files[part][:-1] + b"x"
    assert sr.main(["restore", str(tmp_path / "back")], rel) == 1
    assert not (tmp_path / "back" / DB).exists()


def test_the_monitor_alerts_on_a_stale_failed_missing_or_outsized_copy(monkeypatch):
    at = dt.datetime(2027, 1, 10, tzinfo=dt.timezone.utc)

    def release(**files):
        assets = [{"name": n, "updated_at": (at - dt.timedelta(hours=h)).isoformat(), "size": s}
                  for n, (h, s) in files.items()]
        return lambda method, path: {"id": 1} if path == "releases/tags/state" else assets

    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert monitor.check_state_copy(None, at, release()) is None
    monkeypatch.setenv("GITHUB_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    check = lambda files: monitor.check_state_copy(None, at, release(**files))   # noqa: E731
    assert check({MAN: (12, 900)}) == []
    assert check({DB: (12, 1_100_000_000)}) == []                               # before the first publish in parts
    assert "31 hours old" in check({MAN: (31, 900)})[0]
    assert "no copy" in check({})[0]
    assert "failed" in check({MAN: (1, 900), "state-publish-failed.json": (1, 90)})[0]
    assert "2 GiB" in check({MAN: (1, 900), "big.parquet": (1, 1_700_000_000)})[0]
    assert "forecast log copy" in monitor.CHECKS


def test_a_file_already_there_is_left_alone(tmp_path):
    rel = Fake()
    files = build(tmp_path)
    assert sr.main(["publish", *map(str, files)], rel) == 0
    rel.plan = {"upload": ["fail"] * 9}   # nothing has changed, so nothing but the manifest is uploaded
    rel.plan[("upload", MAN + ".next")] = ["ok"]
    assert sr.main(["publish", *map(str, files)], rel) == 0
    assert sr.FAILED not in rel.files


def test_one_listing_serves_until_the_release_changes(monkeypatch):
    calls = []

    def gh(self, *args):
        calls.append(args)
        if args[1].endswith("tags/state"):
            return '{"id": 7}'
        return '[{"name": "a", "id": 1}]' if args[0] == "api" and "-X" not in args else ""

    monkeypatch.setattr(sr.Release, "_gh", gh)
    rel = sr.Release("o/r", "state")
    rel.assets(), rel.assets()
    assert len(calls) == 2
    rel.delete({"id": 1})
    rel.assets()
    assert len(calls) == 4            # the delete, then one listing; the release's id is remembered


def test_a_restore_leaves_the_locked_copies_behind(tmp_path):
    rel = Fake()
    assert sr.main(["publish", *map(str, build(tmp_path))], rel) == 0
    locked = tmp_path / "scotland-shadow-Fri.tar.zst.cms"
    locked.write_bytes(b"ciphertext")
    rel.upload(locked)
    out = tmp_path / "back"
    assert sr.main(["restore", str(out)], rel) == 0
    assert not (out / locked.name).exists()
