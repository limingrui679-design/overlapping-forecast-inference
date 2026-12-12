"""Prospective prediction of disjoint 28-day aggregate losses from EIA records."""

import argparse
import json
import math
from statistics import NormalDist
import numpy as np
import pandas as pd
from tools.sources import ROOT

NOMINAL = 0.8
RULES = ("Independent days", "Training AR(1)", "Empirical blocks")


def blocks(daily, start, end):
    """Disjoint complete calendar blocks; unused year-end days never cross a year."""
    rows = []
    for year in range(start, end + 1):
        for order in range(13):
            first = pd.Timestamp(year, 1, 1) + pd.Timedelta(days=28 * order)
            days = daily.loc[first : first + pd.Timedelta(days=27)]
            if len(days) >= 24:
                rows.append((first, days))
    return rows


def compute():
    raw = pd.read_csv(ROOT / "data/daily.csv.gz", parse_dates=["day"])
    raw = raw[raw.peak <= 2_000_000].copy()
    raw["loss"] = 100 * (raw.forecast_ae - raw.lag_ae) / raw.load
    daily = (
        raw.pivot(index="day", columns="region", values="loss")
        .dropna()
        .sort_index()
        .mean(axis=1)
    )
    train = daily.loc["2020":"2022"]
    test = blocks(daily, 2023, 2024)
    distribution = sorted(float(v.mean()) for _, v in blocks(daily, 2020, 2022))
    n = len(distribution)
    rank = math.floor((n + 1) * (1 - NOMINAL) / 2 + 1e-10)
    assert rank >= 1
    empirical = (distribution[rank - 1], distribution[n - rank])
    mean = float(train.mean())
    sd = float(train.std())
    # Estimate lag one on genuinely adjacent days, excluding gaps.
    lag = train.copy()
    lag.index = lag.index + pd.Timedelta(days=1)
    rho = float(pd.concat([train, lag], axis=1).dropna().corr().iloc[0, 1])
    z = NormalDist().inv_cdf((1 + NOMINAL) / 2)
    rows = []
    for first, series in test:
        pos = np.arange(28)  # Set before the block starts, including days later missing.
        spread = sd * z / np.sqrt(len(pos))
        serial = sd * z * np.sqrt(np.mean(rho ** np.abs(pos[:, None] - pos[None, :])))
        y = float(series.mean())
        for name, (lo, hi) in zip(
            RULES,
            [(mean - spread, mean + spread), (mean - serial, mean + serial), empirical],
        ):
            miss = max(lo - y, y - hi, 0.0)
            rows.append(
                dict(
                    start=str(first.date()),
                    year=first.year,
                    n=len(series),
                    rule=name,
                    observed=round(y, 6),
                    lower=round(lo, 6),
                    upper=round(hi, 6),
                    covered=int(miss == 0),
                    width=hi - lo,
                    score=hi - lo + 2 * miss / (1 - NOMINAL),
                )
            )
    summary = []
    for period in ("2023–24", "2023", "2024"):
        for rule in RULES:
            group = [
                r
                for r in rows
                if r["rule"] == rule
                and (period == "2023–24" or int(period) == r["year"])
            ]
            summary.append(
                dict(
                    period=period,
                    rule=rule,
                    blocks=len(group),
                    inside=sum(r["covered"] for r in group),
                    coverage=round(100 * np.mean([r["covered"] for r in group]), 3),
                    width=round(np.mean([r["width"] for r in group]), 6),
                    score=round(np.mean([r["score"] for r in group]), 6),
                )
            )
    return dict(
        training_blocks=n,
        test_blocks=len(test),
        rho=round(rho, 8),
        rows=summary,
        blocks=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    check = p.parse_args().check
    out = compute()
    for r in out["blocks"]:
        for k in ("width", "score"):
            r[k] = round(r[k], 6)
    data = json.dumps(out, indent=2, allow_nan=False) + "\n"
    path = ROOT / "showcase/block-prediction.json"
    if check:
        if path.read_text() != data:
            raise SystemExit("Block prediction differs")
    else:
        path.write_text(data)
