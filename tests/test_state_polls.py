"""The spill polls' copy on the `state` release (scripts/state_polls_upload.sh, state_polls_check.py, site.yml).

The script runs against a stand-in `gh` (tests/fixtures/fake_gh.py) and a stand-in `uv` that gives the check's answer."""

import importlib.util
import json
import os
import re
import stat
import subprocess
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "state_polls_upload.sh"
FILES = ["live_history.parquet", "live_latest.parquet", "poll_log.parquet", "live_coverage.parquet"]
OTHER = ("dipcast.duckdb", "forecast log")
OLD = [(f, "old") for f in FILES] + [OTHER]


def run(tmp_path, assets=OLD, plan=None, check=0, missing=()):
    bin_dir, state = tmp_path / "bin", tmp_path / "state"
    bin_dir.mkdir()
    state.mkdir()
    for name, body in (("gh", f'exec python3 "{ROOT}/tests/fixtures/fake_gh.py" "$@"'), ("uv", f"exit {check}")):
        p = bin_dir / name
        p.write_text(f"#!/bin/sh\n{body}\n")
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
    for f in FILES:
        if f not in missing:
            (state / f).write_text("new")
    release = tmp_path / "release.json"
    release.write_text(json.dumps({"assets": [{"id": i + 1, "name": n, "data": d} for i, (n, d) in enumerate(assets)],
                                   "next_id": len(assets) + 1, "log": []}))
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "FAKE_GH_STATE": str(release),
           "FAKE_GH_PLAN": json.dumps(plan or {}), "RETRY_WAIT": "0", "DIPCAST_STATE": str(state)}
    p = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
    return p, {a["name"]: a["data"] for a in json.loads(release.read_text())["assets"]}


def test_the_four_poll_files_are_replaced_and_nothing_else(tmp_path):
    p, assets = run(tmp_path)
    assert p.returncode == 0, p.stdout + p.stderr
    assert assets == {**dict.fromkeys(FILES, "new"), OTHER[0]: OTHER[1]}   # no .prev or .next left either


def test_files_the_release_never_had_go_up(tmp_path):
    p, assets = run(tmp_path, assets=[OTHER])
    assert p.returncode == 0, p.stdout + p.stderr
    assert assets == {**dict.fromkeys(FILES, "new"), OTHER[0]: OTHER[1]}


@pytest.mark.parametrize("why", [{"check": 1}, {"missing": ["poll_log.parquet"]}, {"plan": {"list": ["fail"]}},
                                 {"plan": {"download": ["fail"]}}])
def test_nothing_goes_up_when_the_state_is_partial_or_the_release_cannot_be_read(tmp_path, why):
    p, assets = run(tmp_path, **why)
    assert p.returncode == 1
    assert assets == dict(OLD)


def test_a_failed_upload_keeps_the_old_file_and_stops_before_the_coverage(tmp_path):
    p, assets = run(tmp_path, plan={"upload": ["ok", "ok", "fail", "fail", "fail"]})
    assert p.returncode == 1
    assert [assets[f] for f in FILES] == ["new", "new", "old", "old"]


def _check(tmp_path, old, new):
    spec = importlib.util.spec_from_file_location("state_polls_check", ROOT / "scripts" / "state_polls_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for side, days in (("old", old), ("new", new)):
        (tmp_path / side).mkdir()
        for name in mod.GROWING:
            if days is not None:
                pd.DataFrame({"fetched_at": pd.to_datetime([f"2026-12-{d:02d}" for d in days], utc=True)}).to_parquet(tmp_path / side / name)
    return mod.problems(tmp_path / "old", tmp_path / "new")


@pytest.mark.parametrize("old, new, ok", [([1, 2], [1, 2, 3], True), ([1, 2], [1, 2], True), (None, [1], True),
                                          ([1, 2, 3], [2, 3], False), ([1, 5], [1, 2, 3], False), ([1], [], False)])
def test_only_a_state_that_has_grown_may_replace_the_release(tmp_path, old, new, ok):
    assert (_check(tmp_path, old, new) == []) is ok


def test_site_yml_runs_it_after_full_builds_and_it_cannot_fail_the_build():
    wf = (ROOT / ".github" / "workflows" / "site.yml").read_text()
    step = wf.split("      - name: Copy the spill polls to the rolling release", 1)[1].split("\n      - ", 1)[0]
    assert "run: scripts/state_polls_upload.sh" in step and os.access(SCRIPT, os.X_OK)
    assert re.search(r"^        continue-on-error: true$", step, re.M) and re.search(r"^        timeout-minutes: 2\b", step, re.M)
    assert "steps.build.outputs.pages_only != 'true' && steps.state-release.outputs.published != 'true'" in step
    # Not in a run that has just put the whole state up.
    full = wf.split("        id: state-release\n", 1)[1].split("\n      - ", 1)[0]
    assert full.index("scripts/state_release.py publish") < full.index('echo "published=true" >> "$GITHUB_OUTPUT"')
