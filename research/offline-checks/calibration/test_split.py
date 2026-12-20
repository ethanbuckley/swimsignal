import unittest
from intervals import time_split_report

class Split(unittest.TestCase):
    def setUp(self):
        def dt(d):
            return f'2026-01-{d:02d}T00:00:00Z'
        self.cut = dt(11)
        self.rows = [dict(forecast_id=str(i), issued_at=dt(i), target_at=dt(i+1),
                          observed_at=dt(i+2), lower=1, upper=2, observed=3)
                     for i in range(1,15)]
    def test_delayed_and_no_leak(self):
        r = time_split_report(self.rows, self.cut)
        self.assertEqual((r['n_calibration'], r['excluded_crossing_cutoff'], r['baseline']['overall']['n']), (9,1,4))
        self.rows[-1]['observed'] = 100
        self.assertEqual(time_split_report(self.rows, self.cut)['widening'], r['widening'])
    def test_invalid(self):
        for bad in [dict(issued_at='2026-01-01'),dict(forecast_id='1'),dict(observed_at=self.cut)]:
            with self.assertRaises(ValueError):
                time_split_report(self.rows[:-1]+[dict(self.rows[-1], **bad)], self.cut)
