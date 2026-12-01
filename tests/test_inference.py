import unittest

import numpy as np
from scipy.linalg import toeplitz

from overlapci import calendar_interval, compare, mean_variance, window_weights
from overlapci.calendar import geometry
from overlapci.intervals import draws, rolling


class KnownQuantities(unittest.TestCase):
    def test_known_covariance_and_explicit_windows(self):
        rng = np.random.default_rng(391)
        for n, w in [(14, 1), (31, 7), (101, 28)]:
            x = rng.normal(size=n)
            weights = window_weights(n, w)
            raw = np.stack([x[i : i + w] for i in range(n - w + 1)])
            np.testing.assert_allclose(raw.mean(), weights @ x)
            for rho in [-0.6, 0, 0.74, 0.88]:
                mat = toeplitz(rho ** np.arange(n))
                np.testing.assert_allclose(
                    mean_variance(weights, rho, 2), 2 * weights @ mat @ weights
                )
            boot = draws(x, 4, 60, rng)
            np.testing.assert_allclose(
                boot @ weights, np.array([rolling(row, w).mean() for row in boot])
            )

    def test_calendar_excludes_invalid_windows_and_preserves_elapsed_lags(self):
        start = np.datetime64("2024-01-01")
        p = np.array([0, 1, 2, 4, 5, 6, 7, 20, 21, 22])
        dates = start + p
        x = np.arange(len(p))
        r = calendar_interval(dates, x, 3, rho=0.5)
        self.assertEqual(r.valid_windows, 4)
        self.assertEqual(r.artificial_windows_if_compressed, 4)
        np.testing.assert_allclose(
            r.center, np.mean([np.mean(x[i : i + 3]) for i in (0, 3, 4, 7)])
        )
        idx, w, _ = geometry(dates, 3)
        q = w[idx]
        direct = q @ (0.5 ** np.abs(p[:, None] - p[None, :])) @ q
        np.testing.assert_allclose(mean_variance(w, 0.5), direct)
        with self.assertRaises(ValueError):
            geometry(dates[::-1], 3)
        with self.assertRaises(ValueError):
            geometry(dates, 8)

    def test_public_api_validation_determinism_and_location_invariance(self):
        x = np.arange(28, dtype=float)
        a = compare(x, 7, repetitions=99)
        b = compare(x + 4, 7, repetitions=99)
        for method, i in a.items():
            np.testing.assert_allclose(
                [b[method].low, b[method].high], [i.low + 4, i.high + 4]
            )
        self.assertEqual(a, compare(x, 7, repetitions=99))
        with self.assertRaises(ValueError):
            compare([0.0] * 11)
        with self.assertRaises(ValueError):
            compare(np.r_[x, np.nan])
        with self.assertRaises(ValueError):
            compare(x, repetitions=90.5)
        with self.assertRaises(ValueError):
            mean_variance([0.5, 0.5], 0.7, kind="ma1")
        with self.assertRaises(ValueError):
            geometry(["NaT", "2024-01-01"], 1)

    def test_bartlett_matches_explicit_sandwich_matrix(self):
        x = np.random.default_rng(184).normal(size=81)
        series = rolling(x, 7)
        z = series - series.mean()
        t = len(z)
        band = 14
        W = np.maximum(
            0, 1 - np.abs(np.subtract.outer(np.arange(t), np.arange(t))) / (band + 1)
        )
        exact = np.sqrt(z @ W @ z) / t
        from scipy.stats import norm

        self.assertAlmostEqual(
            compare(x, 7, repetitions=99)["bartlett_hac"].high,
            series.mean() + norm.ppf(0.975) * exact,
        )
