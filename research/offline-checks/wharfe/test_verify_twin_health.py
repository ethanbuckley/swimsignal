import json
import unittest

from verify_twin_health import read_entry, verify


class TwinHealthTests(unittest.TestCase):
    def test_success_from_health_or_build_log(self):
        entry = {"on": True, "state": "ok", "rows": 63, "attempt": 2, "gauges": 9}
        summary = {"river_twin_log": entry, "generated_at": "2026-12-16T12:05:00+00:00"}
        for text in (json.dumps(summary), json.dumps(entry), f"INFO site built: {summary!r}"):
            with self.subTest(text=text):
                self.assertEqual(verify(read_entry(text))[0], 0)
                self.assertIn("63 Wharfe rows", verify(read_entry(text))[1])

    def test_previous_slot_and_retry_outcomes(self):
        for state, detail in (("slot done", "Prior slot"), ("slot attempts used", "exhausted (2)")):
            with self.subTest(state=state):
                code, message = verify({"on": True, "rows": 0, "state": state, "attempts": 2})
                self.assertEqual(code, 1)
                self.assertIn(detail, message)

    def test_other_unconfirmed_outcomes(self):
        entries = [
            {"on": False},
            {"on": True, "no refresh": True},
            {"on": True, "state": "no rows", "rows": 0},
            {"on": True, "state": "error", "rows": 0, "error": "timeout"},
        ]
        for entry in entries:
            with self.subTest(entry=entry):
                self.assertEqual(verify(entry)[0], 1)

    def test_invalid_or_ambiguous_evidence(self):
        for rows in (True, "70", 0, -1):
            self.assertEqual(verify({"on": True, "state": "ok", "rows": rows})[0], 2)
        for text in ("{}", '{"river_twin_log": null}', "site built: {}\nsite built: {}"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_entry(text)


if __name__ == "__main__":
    unittest.main()
