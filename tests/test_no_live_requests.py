"""The guard in tests/conftest.py: no test reaches a live service, and a site build still does."""

import os
import socket
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import conftest
import httpx
import pytest

from dipcast import beach_gauges, wavenet

EXAMPLE = "https://environment.data.gov.uk/flood-monitoring/id/stations"


def _asked() -> list[str]:
    """What the guard refused, taken off its list so that this test does not fail for it."""
    out = list(conftest._ASKED)
    conftest._ASKED.clear()
    return out


@pytest.mark.parametrize("ask", [lambda: httpx.get(EXAMPLE), lambda: urllib.request.urlopen(EXAMPLE),
                                 lambda: socket.create_connection(("192.0.2.1", 443), timeout=1),
                                 lambda: socket.getaddrinfo("environment.data.gov.uk", 443)])
def test_a_request_is_refused_before_it_leaves_and_is_noted(ask):
    with pytest.raises((OSError, httpx.HTTPError)):
        ask()
    asked = _asked()
    assert asked and all(a.startswith(("environment.data.gov.uk", "192.0.2.1", "a live service")) for a in asked)


def test_this_machine_can_still_be_reached():
    with socket.create_server(("127.0.0.1", 0)) as server:
        socket.create_connection(server.getsockname(), timeout=2).close()
    assert not _asked()


def test_a_site_build_still_reads_the_buoys_and_the_gauges(monkeypatch):
    """The guard and the two switches are the tests' own: with nothing set, as in site.yml, both are asked."""
    for name in (beach_gauges.ENV, wavenet.ENV):
        monkeypatch.delenv(name)
    workflow = (Path(__file__).parents[1] / ".github/workflows/site.yml").read_text()
    assert beach_gauges.ENV not in workflow and wavenet.ENV not in workflow
    buoys, gauges, now = [], [], datetime(2026, 12, 25, 12, tzinfo=UTC)

    def down(into):
        def fetch(what):
            into.append(what)
            raise OSError("down")
        return fetch

    assert wavenet.load(fetch=down(buoys), now=now)["state"] == "unavailable"
    beach_gauges.load(fetch=down(gauges), now=now)
    assert buoys == [wavenet.URL] and gauges
    build = (Path(__file__).parents[1] / "scripts/build_site.py").read_text()
    assert "wavenet.load()" in build and "beach_gauges.start()" in build


def test_a_program_a_test_starts_is_sent_nowhere():
    code = f"import urllib.request as u\ntry: u.urlopen({EXAMPLE!r}, timeout=5)\nexcept OSError as e: print(e.reason)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=dict(os.environ), timeout=60)
    assert "refused" in out.stdout
