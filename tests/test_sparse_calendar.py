import unittest
from decimal import Decimal, localcontext

from overlapci.intervals import mean_variance

import numpy as np

from overlapci.calendar import calendar_interval, geometry
from overlapci.sparse import ar1_quadratic, window_weights


class SparseTest(unittest.TestCase):
    def test_integer_gaps_and_negative_autocorrelation(self):
        days = np.array([1, 2, 3, 7, 8, 9, 10, 16], dtype="datetime64[D]")
        for width in (1, 2, 3, 4):
            positions, weights, count = window_weights(days, width)
            old_positions, dense, dense_count = geometry(days, width)
            np.testing.assert_array_equal(positions, old_positions)
            np.testing.assert_allclose(weights, dense[positions])
            self.assertEqual(count, dense_count)
            for rho in (-0.7, 0, 0.745, 0.9):
                brute = (
                    weights @ (rho ** np.abs(positions[:, None] - positions)) @ weights
                )
                self.assertAlmostEqual(ar1_quadratic(positions, weights, rho), brute)

    def test_very_long_gap_is_not_compressed(self):
        dates = np.array([0, 1, 120000000, 120000001], dtype="datetime64[D]")
        fit = calendar_interval(dates, [1, 3, 5, 7], 2, rho=0.6)
        self.assertEqual((fit.valid_windows, fit.calendar_span), (2, 120000002))
        self.assertEqual(fit.center, 4.0)

    def test_nearly_alternating_process_against_high_precision_covariance(self):
        n = 100
        rho = float(np.nextafter(-1.0, 0.0))
        w = np.full(n, 1 / n)
        with localcontext() as ctx:
            ctx.prec = 80
            r = Decimal.from_float(rho)
            weight = Decimal.from_float(float(w[0]))
            truth = float(
                weight**2 * (n + 2 * sum((n - h) * r**h for h in range(1, n)))
            )
        for result in (ar1_quadratic(np.arange(n), w, rho), mean_variance(w, rho)):
            self.assertGreater(result, 0)
            self.assertAlmostEqual(result / truth, 1.0, places=10)
