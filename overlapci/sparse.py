"""Compute window weights and AR(1) covariance on observed dates only."""

import numpy as np


def window_weights(dates, width):
    dates = np.asarray(dates, dtype="datetime64[D]")
    if dates.ndim != 1 or not dates.size or np.isnat(dates).any():
        raise ValueError("one known date per observation required")
    positions = (dates - dates[0]).astype(int)
    gaps = np.diff(positions)
    if np.any(gaps <= 0):
        raise ValueError("unique dates in ascending order required")
    if type(width) is not int or not 1 <= width <= len(dates):
        raise ValueError("invalid window width")
    breaks = np.flatnonzero(gaps > 1) + 1
    boundaries = np.r_[0, breaks, len(dates)]
    memberships = np.zeros(len(dates), dtype=float)
    windows = 0
    for start, end in zip(boundaries[:-1], boundaries[1:], strict=True):
        length = end - start
        count = int(length - width + 1)
        if count <= 0:
            continue
        offsets = np.arange(length)
        # Count feasible window starts containing this offset in its run.
        memberships[start:end] = (
            np.minimum(offsets, count - 1) - np.maximum(0, offsets - width + 1) + 1
        )
        windows += count
    if not windows:
        raise ValueError("no complete calendar window")
    return positions, memberships / (width * windows), windows


def ar1_quadratic(positions, weights, rho):
    if not np.isfinite(rho) or abs(rho) >= 1:
        raise ValueError("correlation must lie strictly between -1 and 1")
    days = np.asarray(positions)
    w = np.asarray(weights, dtype=float)
    if (
        days.ndim != 1
        or not len(days)
        or days.dtype.kind not in "iu"
        or w.shape != days.shape
        or not np.isfinite(w).all()
        or np.any(days[1:] <= days[:-1])
    ):
        raise ValueError(
            "expected strictly increasing integer positions and aligned finite weights"
        )
    # Express the weighted sum in independent AR innovations. Every term in
    # its variance is nonnegative, even when consecutive losses almost cancel.
    tail = float(w[-1])
    variance = 0.0
    for i in range(len(days) - 1, 0, -1):
        gap = int(days[i]) - int(days[i - 1])
        phi = rho**gap
        variance += (1 - abs(phi)) * (1 + abs(phi)) * tail**2
        tail = w[i - 1] + phi * tail
    return float(tail**2 + variance)
