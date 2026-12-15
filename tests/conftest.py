"""Shared test settings."""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

# No test writes into a real cache. The cache is data/cache locally (shared by every checkout's runs) and state/cache
# in site.yml, whose tests run before the build restores its state into that same folder. Tests wrote share cards and
# gauge readings there (main 6be782d1). Set before dipcast is imported: several modules bind paths under the cache at
# import time (rainfall.CACHE, reviews.CACHE, ...). Each process, so each xdist worker, gets its own empty folder.
_CACHE = tempfile.mkdtemp(prefix="dipcast-test-cache-")
os.environ["DIPCAST_CACHE"] = _CACHE
atexit.register(shutil.rmtree, _CACHE, ignore_errors=True)
# Nor does a test read switches.toml: a switch turned on there would change what tests expect. Tests of the file
# itself call dipcast.load_switches directly (tests/test_switches.py).
os.environ["DIPCAST_SWITCHES"] = "off"

import pytest

from dipcast import beach_gauges, config

assert config.CACHE == Path(_CACHE), "dipcast.config was imported before tests/conftest.py"


@pytest.fixture(autouse=True)
def _no_live_gauge_readings(monkeypatch):
    """No test reads the EA's live rain gauges: a page build would start a fetch (beach_gauges.collect) whose readings
    then stay in the module for later tests. Tests of the gauges pass their own source and readings."""
    monkeypatch.setenv(beach_gauges.ENV, "off")
    beach_gauges.reset()
    beach_gauges.use({})
    yield
    beach_gauges.reset()
    beach_gauges.use({})
