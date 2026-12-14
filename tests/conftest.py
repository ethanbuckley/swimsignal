"""Shared test settings."""

import pytest

from dipcast import beach_gauges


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
