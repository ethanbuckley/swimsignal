import unittest
from intervals import high_flow_diagnostics

class HighFlowTest(unittest.TestCase):
    def test_calibration_threshold_and_exclusions(self):
        def row(y, gauge, pred=0):
            return {'observed': y, 'lower': 0, 'upper': 5, 'gauge': gauge, 'prediction': pred}
        early = [row(1, 'a'), row(4, 'a'), row(2, 'b')]
        later = [row(4, 'a', 3), row(1, 'a', 2), row(99, 'new'), row(20, None)]
        report = high_flow_diagnostics(early, later, quantile=.9)
        self.assertEqual(report['thresholds'], {'a': 4, 'b': 2})
        self.assertEqual(report['peak']['mean_signed_bias'], -1)
        self.assertEqual(report['other']['mean_signed_bias'], 1)
        self.assertEqual(report['peak']['coverage'], 1)
        self.assertEqual((report['missing_gauge'], report['unseen_gauge']), (1, 1))
        self.assertEqual(report['peak']['n'], 1)

    def test_fixed_threshold_and_empty_bucket(self):
        row = {'observed': 2, 'lower': 0, 'upper': 1, 'gauge': 'x', 'prediction': 1}
        report = high_flow_diagnostics([row], [row], thresholds={'x': 3})
        self.assertIsNone(report['peak']['coverage'])
        self.assertEqual(report['other']['coverage'], 0)

if __name__ == '__main__':
    unittest.main()
