import math
import unittest
from intervals import conformal_widening, diagnostics

class CoverageTests(unittest.TestCase):
    def test_order_statistic_and_later_evaluation(self):
        calibration = [{'observed': x, 'lower': 0, 'upper': 1} for x in range(10)]
        q = conformal_widening(calibration, 0.8)
        self.assertEqual(q, 7)
        later = [{'observed': 8, 'lower': 0, 'upper': 1, 'group': 'a'},
                 {'observed': 10, 'lower': 0, 'upper': 1, 'group': 'b'}]
        report = diagnostics(later, q, 'group')
        self.assertEqual(report['overall']['coverage'], .5)
        self.assertEqual(report['groups']['a']['covered'], 1)
        self.assertEqual(report['groups']['b']['covered'], 0)

    def test_small_sample_and_invalid_intervals(self):
        self.assertTrue(math.isinf(conformal_widening([{'observed': 1, 'lower': 0, 'upper': 2}], .9)))
        with self.assertRaises(ValueError):
            diagnostics([{'observed': 1, 'lower': 2, 'upper': 0}])

if __name__ == '__main__':
    unittest.main()
