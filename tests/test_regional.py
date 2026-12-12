import unittest
import numpy as np
from comparisons.regional import cross_section


class RegionalTests(unittest.TestCase):
    def test_perfect_comovement_and_cancellation(self):
        x = np.arange(6, dtype=float)
        full, diag, shares = cross_section(np.column_stack((x, x)))
        self.assertAlmostEqual(full / diag, 2)
        np.testing.assert_allclose(shares, [0.5, 0.5])
        with self.assertRaises(ValueError):
            cross_section(np.column_stack((x, -x)))
