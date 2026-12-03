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
    carry = 0.0
    total = float(weights @ weights)
    for i, gap in enumerate(np.diff(positions), start=1):
        carry = rho ** int(gap) * (carry + weights[i - 1])
        total += 2 * weights[i] * carry
    return total
