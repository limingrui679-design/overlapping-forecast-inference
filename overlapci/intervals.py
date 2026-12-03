"""Intervals for the mean of overlapping averages of equally spaced paired daily losses."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.stats import norm, t


@dataclass(frozen=True)
class Interval:
    estimate: float
    low: float
    high: float


@lru_cache(maxsize=128)
def critical(probability, df):
    return float(norm.ppf(probability) if df == 0 else t.ppf(probability, df))


def window_weights(n, width):
    if type(width) is not int or not 1 <= width <= n:
        raise ValueError(
            "width must be an integer between 1 and the daily sample length"
        )
    # A day contributes to as many windows as cover it. The edges are not equally weighted.
    return np.convolve(np.ones(n - width + 1), np.ones(width)) / (
        width * (n - width + 1)
    )


def mean_variance(weights, rho, variance=1.0, kind="ar"):
    w = np.asarray(weights, dtype=float)
    if (
        w.ndim != 1
        or not len(w)
        or not np.isfinite(w).all()
        or not np.isfinite(rho)
        or abs(rho) >= 1
        or not np.isfinite(variance)
        or variance < 0
    ):
        raise ValueError("invalid weights, correlation or marginal variance")
    if kind == "ma1":
        if abs(rho) > 0.5:
            raise ValueError(
                "stationary MA(1) lag-one correlation must be within [-0.5, 0.5]"
            )
        return float(variance * (w @ w + 2 * rho * (w[1:] @ w[:-1])))
    if kind != "ar":
        raise ValueError("kind must be ar or ma1")
    from scipy.signal import lfilter

    # Independent innovation weights avoid subtracting nearly equal quadratic forms.
    tail = lfilter([1.0], [1.0, -rho], w[::-1])[::-1]
    innovation_scale = (1 - abs(rho)) * (1 + abs(rho))
    return float(variance * (tail[0] ** 2 + innovation_scale * np.sum(tail[1:] ** 2)))


def draws(x, block, repetitions, rng):
    n = len(x)
    if type(repetitions) is not int or repetitions < 30 or not 1 <= block <= n:
        raise ValueError("invalid block length or bootstrap draw count")
    starts = rng.integers(0, n, (repetitions, (n + block - 1) // block))
    offsets = (starts[:, :, None] + np.arange(block)) % n
    return x[offsets.reshape(repetitions, -1)[:, :n]]


def rolling(x, width):
    sums = np.r_[0.0, np.cumsum(x)]
    return (sums[width:] - sums[:-width]) / width


def symmetric(estimate, error, z):
    return Interval(
        float(estimate), float(estimate - z * error), float(estimate + z * error)
    )


def estimates(x, width, rho, boot, confidence=0.95):
    w = window_weights(len(x), width)
    windows = rolling(x, width)
    n = len(windows)
    center = float(w @ x)
    q = (1 + confidence) / 2
    iid = symmetric(center, windows.std(ddof=1) / np.sqrt(n), critical(q, n - 1))
    z = windows - windows.mean()
    bandwidth = min(n - 1, max(2 * width, int(np.ceil(n ** (1 / 3)))))
    lrv = z @ z / n + sum(
        2 * (1 - lag / (bandwidth + 1)) * (z[lag:] @ z[:-lag]) / n
        for lag in range(1, bandwidth + 1)
    )
    hac = symmetric(center, np.sqrt(max(0.0, lrv) / n), critical(q, 0))
    nonoverlap = windows[::width]
    independent = symmetric(
        nonoverlap.mean(),
        nonoverlap.std(ddof=1) / np.sqrt(len(nonoverlap)),
        critical(q, len(nonoverlap) - 1),
    )
    # Rebuilding each rolling mean and then averaging equals its primitive-day weighted sum.
    quant = np.quantile(np.einsum("ij,j->i", boot, w), [(1 - confidence) / 2, q])
    # Every wrapped bootstrap position samples each primitive day uniformly.
    # Its conditional mean is the unweighted daily mean even at the window edges.
    boot_center = float(x.mean())
    basic = Interval(
        center,
        float(center + boot_center - quant[1]),
        float(center + boot_center - quant[0]),
    )
    working = symmetric(
        center, np.sqrt(mean_variance(w, rho, x.var(ddof=1))), critical(q, 0)
    )
    return {
        "iid_windows": iid,
        "nonoverlap_t": independent,
        "bartlett_hac": hac,
        "primitive_block": basic,
        "working_ar": working,
    }


def compare(
    daily, width=7, *, rho=0.0, block=None, repetitions=999, seed=311, confidence=0.95
):
    """Return five intervals. Input order is chronological and adjacent days must be consecutive."""
    x = np.asarray(daily, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all() or len(x) < 12:
        raise ValueError("supply at least 12 finite paired daily losses")
    if type(width) is not int or not 1 <= width <= len(x) // 2:
        raise ValueError("at least two complete disjoint windows are required")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between zero and one")
    b = int(np.ceil(2 * len(x) ** (1 / 3))) if block is None else block
    if type(b) is not int:
        raise ValueError("block length must be an integer")
    return estimates(
        x, width, rho, draws(x, b, repetitions, np.random.default_rng(seed)), confidence
    )
