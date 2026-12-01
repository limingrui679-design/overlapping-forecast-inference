"""Estimate all valid windows in 2023–2024 and calibrate against the exact observed missingness pattern."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import lfilter

from overlapci.calendar import calendar_interval, geometry
from overlapci.intervals import critical, mean_variance
from tools.sources import ROOT


def run(out):
    fit = json.loads((out / "calibration.json").read_text())
    df = pd.read_csv(ROOT / "data/daily.csv.gz", parse_dates=["day"])
    df = df[df.day >= "2023-01-01"].copy()
    df["loss"] = 100 * (df.forecast_ae - df.lag_ae) / df.load
    rows = []
    sim = []
    for screened in (True, False):
        kept = df[df.peak <= 2_000_000] if screened else df
        wide = kept.pivot(index="day", columns="region", values="loss")
        wide["joint"] = wide.mean(axis=1, skipna=False)
        for col in wide:
            series = wide[col].dropna()
            for width in (1, 7, 28):
                result = calendar_interval(series.index, series, width, rho=fit["rho"])
                rows.append(
                    {
                        "screened": screened,
                        "region": col,
                        "width": width,
                        **asdict(result),
                    }
                )
                if col != "joint" or not screened:
                    continue
                pos, weights, k = geometry(series.index, width)
                for index, rho in enumerate([0.0, fit["rho"], 0.85]):
                    n = len(weights)
                    reps = 1500
                    seed = np.random.default_rng(6551 + index)
                    x = (
                        lfilter(
                            [1.0],
                            [1.0, -rho],
                            seed.normal(size=(reps, n + 250)),
                            axis=1,
                        )[:, -n:]
                        * fit["sd"]
                        * np.sqrt(1 - rho * rho)
                    )
                    center = np.einsum("ij,j->i", x[:, pos], weights[pos])
                    se = np.sqrt(mean_variance(weights, rho, fit["sd"] ** 2))
                    covered = int((np.abs(center) <= critical(0.975, 0) * se).sum())
                    sim.append(
                        {
                            "width": width,
                            "rho": rho,
                            "actual_calendar_days": n,
                            "observed_days": len(pos),
                            "windows": k,
                            "repetitions": reps,
                            "known_covariance_coverage": covered / reps,
                            "covered": covered,
                            "mc_se": np.sqrt(
                                covered / reps * (1 - covered / reps) / reps
                            ),
                        }
                    )
    pd.DataFrame(rows).to_csv(out / "calendar.csv", index=False)
    pd.DataFrame(sim).to_csv(out / "calendar-simulation.csv", index=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "results")
    run(p.parse_args().out)
