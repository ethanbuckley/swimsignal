import json
import tempfile
import unittest
from pathlib import Path

from audit import audit, classify


class TimestampTests(unittest.TestCase):
    def test_precision(self):
        for value, label in [("2026-10-25", "date_only"), ("2026-10-25T01:30", "clock_without_offset"),
                             ("2026-10-25T01:30Z", "explicit_offset"), ("2026-10-25T01:30+01:00", "explicit_offset"),
                             ("", "missing"), ("2026-02-30", "invalid")]:
            with self.subTest(value=value):
                self.assertEqual(classify(value), label)

    def test_audit_counts_synthetic_files(self):
        with tempfile.TemporaryDirectory() as d:
            csv_path = Path(d, "a.csv")
            csv_path.write_text("sampled_at,site\n2026-01-01,a\n2026-01-02,a\n,a\n")
            js = Path(d, "b.json")
            item = {"sampleDateTime": {"inXSDDateTime": {"_value": "2026-01-01T10:00:00"}}}
            js.write_text(json.dumps({"result": {"items": [item]}}))
            out = audit([csv_path, js])["sources"]
            self.assertEqual(out[str(csv_path)]["timing"], {"date_only": 2, "missing": 1})
            self.assertEqual(out[str(js)]["timing"], {"clock_without_offset": 1})
