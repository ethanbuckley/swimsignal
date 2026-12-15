"""switches.toml: the build's feature switches without a site.yml line (src/dipcast/__init__.py)."""

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import dipcast

ROOT = Path(__file__).resolve().parents[1]


def write(tmp_path, text):
    f = tmp_path / "switches.toml"
    f.write_text(text, encoding="utf-8")
    return f


def test_a_switch_in_the_file_is_set_when_the_environment_leaves_it_unset(tmp_path):
    env = {}
    assert dipcast.load_switches(write(tmp_path, 'DIPCAST_X = "1"\n'), env) == {"DIPCAST_X": "1"}
    assert env == {"DIPCAST_X": "1"}


def test_site_yml_passes_an_unset_variable_as_empty_which_counts_as_unset(tmp_path):
    env = {"DIPCAST_X": ""}
    dipcast.load_switches(write(tmp_path, 'DIPCAST_X = "b"\n'), env)
    assert env["DIPCAST_X"] == "b"


def test_a_repository_variable_wins_so_zero_forces_a_switch_off(tmp_path):
    env = {"DIPCAST_X": "0"}
    assert dipcast.load_switches(write(tmp_path, 'DIPCAST_X = "1"\n'), env) == {}
    assert env["DIPCAST_X"] == "0"


def test_an_empty_line_is_off_and_sets_nothing(tmp_path):
    env = {}
    assert dipcast.load_switches(write(tmp_path, 'DIPCAST_X = ""\nDIPCAST_Y = "  "\n'), env) == {}
    assert env == {}


def test_a_missing_file_sets_nothing(tmp_path):
    env = {}
    assert dipcast.load_switches(tmp_path / "switches.toml", env) == {}
    assert env == {}


@pytest.mark.parametrize("text", ['DIPCAST_X = 1\n', 'DIPCAST_X = true\n', 'OTHER = "1"\n', 'DIPCAST_X = "1\n'])
def test_a_misread_switch_stops_the_build(tmp_path, text):
    with pytest.raises(ValueError):
        dipcast.load_switches(write(tmp_path, text), {})


def test_tests_read_no_switches_file():
    assert os.environ.get(dipcast.SWITCHES_OFF_ENV) == "off"
    assert dipcast.SWITCHES_FROM_FILE == {}


def test_a_fresh_import_reads_the_file_under_dipcast_root_before_config(tmp_path):
    write(tmp_path, 'DIPCAST_LAKE_SAT = "1"\n')
    env = {k: v for k, v in os.environ.items() if k not in ("DIPCAST_SWITCHES", "DIPCAST_LAKE_SAT")}
    env.update(DIPCAST_ROOT=str(tmp_path), PYTHONPATH=str(ROOT / "src"))
    out = subprocess.run([sys.executable, "-c", "import dipcast; from dipcast import config; "
                          "print(dipcast.SWITCHES_FROM_FILE, config.LAKE_SAT)"],
                         env=env, capture_output=True, text=True, check=True).stdout.strip()
    assert out == "{'DIPCAST_LAKE_SAT': '1'} True"


def test_the_committed_file_parses_and_names_only_switches_the_code_reads():
    table = tomllib.loads((ROOT / "switches.toml").read_text(encoding="utf-8"))
    assert table, "switches.toml is empty"
    code = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                     for d in ("src", "scripts") for p in (ROOT / d).rglob("*.py"))
    for key, value in table.items():
        assert isinstance(value, str), key
        assert re.search(rf'"{key}"', code), f"{key} is in switches.toml but no Python reads it (a typo?)"


def test_the_committed_file_names_each_switch_once_with_a_note_above_it():
    lines = (ROOT / "switches.toml").read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.startswith("DIPCAST_"):
            assert lines[i - 1].startswith("#"), f"{line.split()[0]} needs a note: its record and what it needs"
