import io
import json
import unittest
from datetime import datetime, timezone
from threading import Barrier
from urllib.parse import parse_qs, urlparse

import ea_timing_probe as probe

NOW = datetime(2026, 12, 16, 14, 8, tzinfo=timezone.utc)
ITEMS = [
    {"dateTime": "2026-12-16T13:00:00Z", "value": 1},
    {"dateTime": "2026-12-16T14:15:00+01:00", "value": "1.3"},
    {"dateTime": "2026-12-16T14:00:00Z", "value": 2},
    {"dateTime": "2026-12-16T13:30:00Z", "value": "nan"},
    {"dateTime": "bad", "value": 1},
]


class TimingProbeTests(unittest.TestCase):
    def test_request_parameters(self):
        def opener(request, timeout):
            url = urlparse(request.full_url)
            self.assertEqual(url.hostname, "environment.data.gov.uk")
            self.assertEqual(url.path, "/flood-monitoring/id/measures/L1907-level-stage-i-15_min-m/readings")
            self.assertEqual(parse_qs(url.query, keep_blank_values=True),
                             {"_sorted": [""], "_limit": ["200"]})
            self.assertEqual(timeout, 15)
            return io.BytesIO(json.dumps({"items": ITEMS}).encode())

        self.assertEqual(probe.recent_levels("L1907", opener=opener), ITEMS)

    def test_default_runs_five_concurrent_requests_and_reports_in_order(self):
        batch = Barrier(5, timeout=3)

        def fetch(gauge):
            batch.wait()
            return ITEMS

        lines = []
        self.assertEqual(probe.run_probe(NOW, fetch=fetch, report=lines.append), 0)
        self.assertEqual([line.split()[0] for line in lines[2:12]], list(probe.GAUGES))
        self.assertTrue(all("3/5 usable  2 in hour (covered)" in line for line in lines[2:12]))
        self.assertIn("Coverage 10/10", lines[-2])
        self.assertIn("Request latency min/median/max", lines[-1])

    def test_sequential_continues_after_timeout_and_short_coverage(self):
        requested = []

        def fetch(gauge):
            requested.append(gauge)
            if gauge == probe.GAUGES[0]:
                raise TimeoutError("fixture timeout")
            return ITEMS[:1] if gauge == probe.GAUGES[1] else ITEMS

        lines = []
        self.assertEqual(probe.run_probe(NOW, fetch=fetch, report=lines.append, workers=1), 1)
        self.assertEqual(requested, list(probe.GAUGES))
        self.assertIn("ERROR fixture timeout", lines[2])
        self.assertIn("1 in hour (insufficient)", lines[3])
        self.assertEqual(lines[-2], "Coverage 8/10 (minimum 2 in hour), 1 failed, 1 insufficient")


if __name__ == "__main__":
    unittest.main()
