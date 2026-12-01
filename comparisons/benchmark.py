"""Cross-check Bartlett/Newey-West endpoints on real forecast differences."""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import norm
from statsmodels.stats.sandwich_covariance import cov_hac

from overlapci.intervals import draws, estimates, rolling


def measure():
    daily = pd.read_csv("results/example.csv").loss.to_numpy()
    rows = []
    for width in (1, 7, 28):
        y = rolling(daily, width)
        bandwidth = min(len(y) - 1, max(2 * width, int(np.ceil(len(y) ** (1 / 3)))))
        fit = sm.OLS(y, np.ones((len(y), 1))).fit()
        se = cov_hac(fit, nlags=bandwidth, use_correction=False)[0, 0] ** 0.5
        ref = fit.params[0] + np.array([-1, 1]) * norm.ppf(0.975) * se
        interval = estimates(
            daily, width, 0, draws(daily, 7, 99, np.random.default_rng(81))
        )["bartlett_hac"]
        error = max(abs(ref[0] - interval.low), abs(ref[1] - interval.high))
        if error > 1e-9:
            raise ValueError((width, error))
        rows.append(
            [
                width,
                len(y),
                bandwidth,
                round(interval.low, 8),
                round(interval.high, 8),
                round(ref[0], 8),
                round(ref[1], 8),
                format(error, ".3g"),
            ]
        )
    return [
        "window_days",
        "windows",
        "bandwidth",
        "native_low",
        "native_high",
        "statsmodels_low",
        "statsmodels_high",
        "max_abs_difference",
    ], rows


if __name__ == "__main__":
    import csv
    import sys

    columns, records = measure()
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(columns)
    output.writerows(records)
