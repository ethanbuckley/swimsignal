"""Unit tests for prototypes/galileo-explorer/build_explorer.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prototypes" / "galileo-explorer"))
import build_explorer as be  # noqa: E402


class TestBuildExplorer(unittest.TestCase):
    def test_rate_handles_none_and_nan(self) -> None:
        r = {"a": 10.0, "h0": 0.0, "b": 2.0}
        self.assertIsNone(be.rate(r, None))
        self.assertIsNone(be.rate(r, float("nan")))
        self.assertAlmostEqual(be.rate(r, 2.0), 40.0)

    def test_water_day_boundary(self) -> None:
        import pandas as pd

        self.assertEqual(be.water_day(pd.Timestamp("2026-12-02T08:59:00Z")), "2026-12-01")
        self.assertEqual(be.water_day(pd.Timestamp("2026-12-02T09:00:00Z")), "2026-12-02")


if __name__ == "__main__":
    unittest.main()
