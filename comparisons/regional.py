"""Freeze covariance on early data and compare regional weighting assumptions."""

import argparse
import csv
import io
import json
from statistics import NormalDist

import numpy as np
import pandas as pd

from overlapci.sparse import ar1_quadratic, window_weights
from tools.sources import ROOT


def cross_section(matrix):
    """Regional covariance contributions under equal regional weights."""
    if (
        matrix.ndim != 2
        or matrix.shape[0] < 2
        or matrix.shape[1] < 2
        or not np.isfinite(matrix).all()
    ):
        raise ValueError("aligned finite region observations required")
    covariance = np.cov(matrix, rowvar=False)
    n = covariance.shape[0]
    diagonal = np.trace(covariance) / n**2
    total = covariance.sum() / n**2
    if total <= 0 or diagonal <= 0:
        raise ValueError("positive portfolio and region variances required")
    shares = covariance.sum(axis=1) / (total * n**2)
    if not np.isclose(total, np.var(matrix.mean(axis=1), ddof=1)):
        raise ArithmeticError("regional aggregation disagrees with portfolio variance")
    return float(total), float(diagonal), shares


def compute():
    daily = pd.read_csv(ROOT / "data/daily.csv.gz", parse_dates=["day"])
    raw = daily[daily.peak <= 2_000_000].copy()
    raw["loss"] = 100 * (raw.forecast_ae - raw.lag_ae) / raw.load
    wide = raw.pivot(index="day", columns="region", values="loss").dropna().sort_index()
    train = wide.loc["2020":"2022"]
    if len(train) != 1043:
        raise ValueError("unexpected training cohort")
    rho = json.loads((ROOT / "results/calibration.json").read_text())["rho"]
    full, diag, shares = cross_section(train.to_numpy())
    metadata = dict(
        regions=list(train.columns),
        shares=shares.round(8).tolist(),
        correlation=train.corr().round(8).values.tolist(),
        rho=rho,
        training=len(train),
    )
    rows = []
    for span, start, end in [
        ("2023–24", "2023", "2024"),
        ("2023", "2023", "2023"),
        ("2024", "2024", "2024"),
    ]:
        series = wide.loc[start:end]
        realised, realised_diag, _ = cross_section(series.to_numpy())
        for width in (1, 7, 28):
            pos, w, windows = window_weights(series.index, width)
            q = ar1_quadratic(pos, w, rho)
            dense = rho ** np.abs(pos[:, None] - pos[None, :])
            np.testing.assert_allclose(q, w @ dense @ w, rtol=1e-12)
            center = float(w @ series.mean(axis=1))
            z = NormalDist().inv_cdf(0.975)
            radius = z * np.sqrt(q * full)
            independent = z * np.sqrt(q * diag)
            rows.append(
                dict(
                    period=span,
                    window=width,
                    days=len(series),
                    windows=windows,
                    estimate=center,
                    joint_low=center - radius,
                    joint_high=center + radius,
                    diagonal_low=center - independent,
                    diagonal_high=center + independent,
                    width_ratio=(full / diag) ** 0.5,
                    observed_ratio=(realised / realised_diag) ** 0.5,
                )
            )
    published = (
        pd.read_csv(ROOT / "results/calendar.csv")
        .query("screened and region=='joint'")
        .set_index("width")
    )
    for r in rows:
        if r["period"] == "2023–24":
            np.testing.assert_allclose(
                r["estimate"], published.loc[r["window"], "center"], atol=1e-10
            )
    return metadata, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    meta, rows = compute()
    rows = [
        {
            k: round(v, 8) if isinstance(v, (float, np.floating)) else v
            for k, v in row.items()
        }
        for row in rows
    ]
    f = io.StringIO()
    writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    for name, content in [
        ("comparisons/regional.csv", f.getvalue()),
        (
            "showcase/regional.json",
            json.dumps(dict(**meta, intervals=rows), separators=(",", ":")) + "\n",
        ),
    ]:
        file = ROOT / name
        if args.write:
            file.write_text(content)
        elif file.read_text() != content:
            raise ValueError(f"{name} differs from reconstruction")
    print(
        "Verified 9 regional comparisons against direct calendar covariance and joint sample means."
    )


if __name__ == "__main__":
    main()
