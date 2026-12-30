"""Shared test settings."""

import atexit
import os
import shutil
import socket
import tempfile
import traceback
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

# Nor reads the EA's live rain gauges or Cefas's wave buoys (beach_gauges.ENV, wavenet.ENV). Set here as well as for each
# test (below), because a fixture that builds pages once for a whole file runs before any test's own settings.
os.environ["DIPCAST_BEACH_GAUGES"] = os.environ["DIPCAST_WAVENET"] = "off"

# No test asks a live service for anything. The runs would count against the limits the live site depends on (the
# Environment Agency's gauges were asked by tests until 25 December 2026), and a test's answer would change with the
# weather. A connection or a name lookup beyond this machine is refused before anything leaves it, and the test that
# tried fails, also where the code under test takes the refusal for a service that is down. A test that starts another
# program is covered through the proxy settings: Python's and curl's requests from it go to a port where nothing listens.
_LOCAL = {"", "localhost", "127.0.0.1", "::1", "0.0.0.0", "::"}
_DEAD_PORT = 9
_DEAD = f"http://127.0.0.1:{_DEAD_PORT}"
_ASKED: list[str] = []
for _name in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
    os.environ[_name] = _DEAD
for _name in ("no_proxy", "NO_PROXY"):
    os.environ[_name] = "localhost,127.0.0.1,::1"
_connect, _connect_ex, _lookup = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo


def _refuse(host, port):
    where = [f"{Path(f.filename).name}:{f.lineno}" for f in traceback.extract_stack() if "dipcast" in f.filename or f.filename.endswith("build_site.py")]
    _ASKED.append(f"{host}:{port}" + (f" from {' < '.join(reversed(where[-4:]))}" if where else ""))
    raise ConnectionRefusedError(f"tests may not contact {host}")


def _guard(real):
    def connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            if str(address[0]) not in _LOCAL:
                _refuse(*address[:2])
            if address[1] == _DEAD_PORT:   # a request on its way to a live service through the proxy setting above
                _refuse("a live service", "through the proxy")
        return real(self, address)
    return connect


def _guarded_lookup(host, port, *args, **kwargs):
    name = host.decode() if isinstance(host, bytes) else host
    if name is not None and name not in _LOCAL:
        _refuse(name, port)
    return _lookup(host, port, *args, **kwargs)


socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = _guard(_connect), _guard(_connect_ex), _guarded_lookup

import pytest

from dipcast import beach_gauges, config, wavenet

assert config.CACHE == Path(_CACHE), "dipcast.config was imported before tests/conftest.py"


@pytest.fixture(autouse=True)
def _no_live_gauge_readings(monkeypatch):
    """No test reads the EA's live rain gauges or Cefas's wave buoys: a page build would start a fetch
    (beach_gauges.collect, wavenet.load) whose readings then stay in the module for later tests. Tests of either pass
    their own source and readings."""
    monkeypatch.setenv(beach_gauges.ENV, "off")
    monkeypatch.setenv(wavenet.ENV, "off")
    beach_gauges.reset()
    beach_gauges.use({})
    yield
    beach_gauges.reset()
    beach_gauges.use({})


@pytest.fixture(autouse=True)
def _no_live_service():
    """Fails the test that asked a live service, with the address and the line it was asked from."""
    _ASKED.clear()
    yield
    asked = list(_ASKED)
    _ASKED.clear()
    assert not asked, f"this test asked a live service: {'; '.join(sorted(set(asked)))}"
