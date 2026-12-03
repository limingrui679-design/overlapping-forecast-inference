"""Finite-window inference for irregular calendars, preserving the elapsed time between observed days."""

from dataclasses import dataclass

import numpy as np

from .intervals import critical, symmetric
from .sparse import ar1_quadratic, window_weights


@dataclass(frozen=True)
class CalendarEstimate:
    center: float
    low: float
    high: float
    eligible_days: int
    valid_windows: int
    artificial_windows_if_compressed: int
    calendar_span: int


def geometry(dates, width):
    dates = np.asarray(dates, dtype="datetime64[D]")
    if np.isnat(dates).any():
        raise ValueError("all observation dates must be known")
    days = dates.astype(int)
    if days.ndim != 1 or not len(days) or np.any(np.diff(days) <= 0):
        raise ValueError("unique dates in ascending order required")
    if type(width) is not int or not 1 <= width <= len(days):
        raise ValueError("invalid window width")
    positions = days - days[0]
    span = int(positions[-1] + 1)
    occupied = np.zeros(span, dtype=int)
    occupied[positions] = 1
    starts = np.where(
        np.convolve(occupied, np.ones(width, dtype=int), "valid") == width
    )[0]
    if not len(starts):
        raise ValueError("no complete calendar window")
    changes = np.zeros(span + 1)
    np.add.at(changes, starts, 1)
    np.add.at(changes, starts + width, -1)
    weights = np.cumsum(changes[:-1]) / (len(starts) * width)
    return positions, weights, len(starts)


def calendar_interval(dates, values, width=7, *, rho=0.0, confidence=0.95):
    positions, w, k = window_weights(dates, width)
    x = np.asarray(values, dtype=float)
    if (
        x.ndim != 1
        or len(x) != len(positions)
        or len(x) < 2
        or not np.isfinite(x).all()
    ):
        raise ValueError("one finite paired loss per date required")
    if not 0 < confidence < 1:
        raise ValueError("invalid confidence level")
    out = symmetric(
        w @ x,
        np.sqrt(ar1_quadratic(positions, w, rho) * x.var(ddof=1)),
        critical((1 + confidence) / 2, 0),
    )
    return CalendarEstimate(
        out.estimate, out.low, out.high, len(x), k, len(x) - width + 1 - k, int(positions[-1]) + 1
    )
