"""scripts/sea_temp_upload.sh's publish(): the release never loses its file (15 Dec 2026).

On 14 Dec 2026 `gh release upload --clobber` deleted the old sea_temp.json and then lost its connection: the release had
no file for a day. These run publish() against a stand-in `gh` (tests/fixtures/fake_gh.py) that fails on request,
under bash and, where it is installed, zsh (launchd runs the job with /bin/zsh)."""

import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "sea_temp_upload.sh"
FAKE = ROOT / "tests" / "fixtures" / "fake_gh.py"
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]
NAME = "sea_temp.json"


def run(tmp_path, shell, assets, plan=None, name=NAME):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    gh = bin_dir / "gh"
    gh.write_text(f'#!/bin/sh\nexec python3 "{FAKE}" "$@"\n')
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    state = tmp_path / "release.json"
    state.write_text(json.dumps({"assets": [{"id": i + 1, "name": n, "data": d} for i, (n, d) in enumerate(assets)],
                                 "next_id": len(assets) + 1, "log": []}))
    new = tmp_path / "made" / name
    new.parent.mkdir(exist_ok=True)
    new.write_text("new")
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "FAKE_GH_STATE": str(state),
           "FAKE_GH_PLAN": json.dumps(plan or {}), "RETRY_WAIT": "0", "SEA_TEMP_LIB": "1"}
    p = subprocess.run([shell, "-c", f'. "{SCRIPT}"; publish "{new}" {name}'], env=env, capture_output=True, text=True,
                       timeout=60)
    st = json.loads(state.read_text())
    return p, {a["name"]: a["data"] for a in st["assets"]}, st["log"]


def gaps(log, name=NAME):
    """Calls after which the release had no `name`."""
    return [i for i, names in enumerate(log) if name not in names]


@pytest.mark.parametrize("shell", SHELLS)
def test_the_new_file_replaces_the_old_one(tmp_path, shell):
    p, assets, log = run(tmp_path, shell, [(NAME, "old")])
    assert p.returncode == 0, p.stdout + p.stderr
    assert assets == {NAME: "new", f"{NAME}.prev": "old"}
    assert "uploaded sea_temp.json" in p.stdout
    # The one moment without the file is between moving the old one aside and renaming the new one in: one request.
    assert len(gaps(log)) == 1


@pytest.mark.parametrize("shell", SHELLS)
def test_a_failed_upload_leaves_the_old_file(tmp_path, shell):
    """The 14 Dec case, now: every upload try fails. The old file stays, and the job says so and fails."""
    p, assets, log = run(tmp_path, shell, [(NAME, "old")], {"upload": ["fail", "fail", "fail"]})
    assert p.returncode == 1
    assert assets == {NAME: "old"}
    assert gaps(log) == []
    assert "the release keeps its old sea_temp.json" in p.stdout


@pytest.mark.parametrize("shell", SHELLS)
def test_a_dropped_connection_after_the_upload_is_not_a_failure(tmp_path, shell):
    """GitHub took the file, then the connection reset: the next step finds it there and carries on."""
    p, assets, _ = run(tmp_path, shell, [(NAME, "old")], {"upload": ["reset"]})
    assert p.returncode == 0, p.stdout + p.stderr
    assert assets == {NAME: "new", f"{NAME}.prev": "old"}


@pytest.mark.parametrize("shell", SHELLS)
def test_a_failed_rename_puts_the_old_file_back(tmp_path, shell):
    """Moving the old file aside works, then renaming the new one in fails every time: the old one goes back."""
    p, assets, log = run(tmp_path, shell, [(NAME, "old")], {"rename": ["ok", "fail", "fail", "fail"]})
    assert p.returncode == 1
    assert assets[NAME] == "old"
    assert assets[f"{NAME}.next"] == "new"
    assert log[-1].count(NAME) == 1


@pytest.mark.parametrize("shell", SHELLS)
def test_a_rename_that_reports_failure_after_working_counts(tmp_path, shell):
    p, assets, _ = run(tmp_path, shell, [(NAME, "old")], {"rename": ["ok", "reset"]})
    assert p.returncode == 0, p.stdout + p.stderr
    assert assets == {NAME: "new", f"{NAME}.prev": "old"}


@pytest.mark.parametrize("shell", SHELLS)
def test_the_first_upload_and_leftovers(tmp_path, shell):
    p, assets, _ = run(tmp_path, shell, [])
    assert p.returncode == 0 and assets == {NAME: "new"}
    # A half-finished run's .next and an older .prev are cleared, never the file the build reads.
    p, assets, log = run(tmp_path, shell, [(NAME, "old"), (f"{NAME}.next", "half"), (f"{NAME}.prev", "older")])
    assert p.returncode == 0, p.stdout + p.stderr
    assert assets == {NAME: "new", f"{NAME}.prev": "old"}
    assert len(gaps(log)) == 1


@pytest.mark.parametrize("shell", SHELLS)
def test_the_wave_file_goes_the_same_way(tmp_path, shell):
    p, assets, _ = run(tmp_path, shell, [("waves.json", "old"), (NAME, "sea")], {"upload": ["fail"] * 3},
                       name="waves.json")
    assert p.returncode == 1 and assets == {"waves.json": "old", NAME: "sea"}


def test_the_job_never_uses_clobber():
    text = SCRIPT.read_text()
    assert not [x for x in text.splitlines() if "--clobber" in x and not x.lstrip().startswith("#")]
    assert 'publish "$OUT" sea_temp.json' in text and 'publish "$WAVES" waves.json' in text
