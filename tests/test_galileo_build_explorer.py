"""Unit tests for prototypes/galileo-explorer/build_explorer.py."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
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


class TestAddinghamCheckFromNewManifest(unittest.TestCase):
    """The build no longer writes spatial.check_addingham; explorer.js works the comparison out from the manifest's
    spatial block and flow stations (stationCheck). A newly built block must still give the Addingham table."""

    NODE = shutil.which("node")

    def _manifest(self, folder: Path) -> dict:
        import numpy as np
        import pandas as pd

        dates = pd.date_range("2026-12-01", periods=5).strftime("%Y-%m-%d")
        rows = []
        for i, d in enumerate(dates):
            for link, flow in (("link0", 20.0 + i), ("link1", 15.0 + 2 * i)):
                rows.append({"date": d, "id": link, "status": "estimated", "flow_m3s": flow, "lo80_m3s": flow - 3, "hi80_m3s": flow + 3})
        pd.DataFrame(rows).to_csv(folder / "wharfe_estimates.csv", index=False)
        (folder / "wharfe_estimates.meta.json").write_text(json.dumps({"commit": "abc1234"}))
        hours = pd.date_range("2026-12-01T09:00Z", periods=24 * 6, freq="h")
        tad_q = pd.Series(np.full(len(hours), 18.0), index=hours)
        lv = {"F1903": pd.Series(np.full(len(hours), 1.0), index=hours)}
        ratings = {"F1903": {"a": 14.0, "h0": 0.0, "b": 1.0}}   # Q = 14 * h, so a steady 14 m3/s
        now = pd.Timestamp("2026-12-07T00:00:00Z")
        block = be.spatial_block(folder, {}, now, ["x", "y"], ratings, lv, tad_q)
        return {"spatial": block, "flow": {"stations": {
            "F2002": {"label": "Tadcaster", "area_km2": 500.0, "kind": "measured", "link": 0},
            "F1903": {"label": "Addingham", "area_km2": 427.0, "kind": "rated", "link": 1}}}}

    @unittest.skipUnless(NODE, "node is not installed")
    def test_new_build_still_gives_the_addingham_comparison(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            m = self._manifest(Path(tmp))
        self.assertNotIn("check_addingham", m["spatial"], "the deleted precomputed field is not rebuilt")
        r = subprocess.run([self.NODE, str(Path(__file__).parent / "helpers" / "galileo_explorer_check.cjs")],
                           input=json.dumps(m), capture_output=True, text=True, check=True)
        out = json.loads(r.stdout)
        rows = out["rows"]
        self.assertEqual(len(rows), 5, "one row for each water day that had closed")
        self.assertEqual([x["date"] for x in rows], m["spatial"]["dates"])
        for i, x in enumerate(rows):
            self.assertAlmostEqual(x["gauge"], 14.0, places=3)           # the rated daily mean from the levels
            self.assertAlmostEqual(x["sp"], 15.0 + 2 * i, places=3)      # the spatial estimate on Addingham's link
            self.assertAlmostEqual(x["ar"], 18.0 / 500.0 * 427.0, places=3)  # area ratio from Tadcaster, computed from the block
            self.assertEqual(x["from"], "Tadcaster")
        self.assertEqual(out["sum"]["n"], 5)
        self.assertEqual(out["sum"]["nHi"], 0)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_committed_manifest_without_the_old_field_still_gives_it(self) -> None:
        p = next((Path(__file__).resolve().parents[1] / "prototypes" / "galileo-explorer" / "data").glob("explorer-wharfe-*.json"), None)
        if p is None:
            self.skipTest("no committed manifest")
        m = json.loads(p.read_text())
        m["spatial"].pop("check_addingham", None)
        r = subprocess.run([self.NODE, str(Path(__file__).parent / "helpers" / "galileo_explorer_check.cjs")],
                           input=json.dumps(m), capture_output=True, text=True, check=True)
        self.assertGreater(len(json.loads(r.stdout)["rows"]), 0)


if __name__ == "__main__":
    unittest.main()
