"""Synthetic, independent demonstration; no external data required."""
import random
from intervals import conformal_widening, diagnostics

rng = random.Random(10)
rows = [{'observed': rng.gauss(0, 1), 'lower': -1.1, 'upper': 1.1,
         'season': 'wet' if i % 2 else 'dry'} for i in range(300)]
calibration, evaluation = rows[:150], rows[150:]
q = conformal_widening(calibration, coverage=.9)
print('Calibration widening:', q)
print('Later baseline:', diagnostics(evaluation, group_key='season'))
print('Later widened:', diagnostics(evaluation, q, group_key='season'))
