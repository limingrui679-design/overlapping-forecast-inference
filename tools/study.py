"""Calibrate on earlier observations, evaluate unseen calendar spans, and run known-mean repeated experiments."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import lfilter
from threadpoolctl import threadpool_limits

from overlapci.intervals import (
    compare,
    critical,
    draws,
    estimates,
    mean_variance,
    symmetric,
    window_weights,
)
from tools.sources import ROOT


def longest(series):
    series = series.dropna().sort_index()
    groups = (series.index.to_series().diff() != pd.Timedelta(days=1)).cumsum()
    return max(
        [g for _, g in series.groupby(groups)],
        key=lambda g: (len(g), -g.index[0].value),
    )


def calibration(daily):
    early = daily[daily.index < "2023-01-01"]
    pair = pd.concat(
        [early, early.shift(1, freq="D").rename("previous")], axis=1
    ).dropna()
    rho = float(np.corrcoef(pair.iloc[:, 0], pair.iloc[:, 1])[0, 1])
    return {
        "start": str(early.index.min().date()),
        "end": str(early.index.max().date()),
        "observations": len(early),
        "adjacent_pairs": len(pair),
        "rho": rho,
        "sd": float(early.std(ddof=1)),
    }


def empirical(out):
    df = pd.read_csv(ROOT / "data/daily.csv.gz", parse_dates=["day"])
    df["loss"] = 100 * (df.forecast_ae - df.lag_ae) / df.load
    all_results = []
    fit = None
    for screened in (True, False):
        kept = df[df.peak <= 2_000_000] if screened else df
        wide = kept.pivot(index="day", columns="region", values="loss")
        wide["joint"] = wide.mean(axis=1, skipna=False)
        if screened:
            fit = calibration(wide.joint.dropna())
        for region in wide:
            test = wide.loc["2023-01-01":"2024-12-31", region].dropna()
            complete = longest(test)
            if region == "joint" and screened:
                complete.rename("loss").rename_axis("date").to_csv(out / "example.csv")
            for width in (1, 7, 28):
                for method, ci in compare(
                    complete, width, rho=fit["rho"], seed=101, repetitions=1999
                ).items():
                    all_results.append(
                        {
                            "screened": screened,
                            "region": region,
                            "width": width,
                            "method": method,
                            "eligible_days": len(test),
                            "run_days": len(complete),
                            "start": str(complete.index[0].date()),
                            "end": str(complete.index[-1].date()),
                            **asdict(ci),
                        }
                    )
    pd.DataFrame(all_results).to_csv(out / "observed.csv", index=False)
    (out / "calibration.json").write_text(json.dumps(fit, indent=2) + "\n")
    return fit


def simulate(fit, out, reps=1000, b=399):
    sigma, rho = fit["sd"], fit["rho"]
    summary = []
    regimes = [
        ("white", 0.0, "ar"),
        ("calibrated", rho, "ar"),
        ("strong", 0.85, "ar"),
        ("moving_average", 0.8 / (1 + 0.8**2), "ma1"),
        ("heavy_tails", rho, "ar"),
    ]
    for sid, (name, persistence, kind) in enumerate(regimes):
        for n in (90, 365):
            path_rng, boot_rng = [
                np.random.default_rng(s)
                for s in np.random.SeedSequence([18371, sid, n]).spawn(2)
            ]
            noise = (
                path_rng.normal(size=(reps, n + 250))
                if name != "heavy_tails"
                else path_rng.standard_t(5, size=(reps, n + 250)) * np.sqrt(3 / 5)
            )
            scale = sigma * (
                np.sqrt(1 - persistence**2) if kind == "ar" else 1 / np.sqrt(1 + 0.8**2)
            )
            x = (
                scale
                * (
                    lfilter([1.0], [1.0, -persistence], noise, axis=1)
                    if kind == "ar"
                    else lfilter([1.0, 0.8], [1.0], noise, axis=1)
                )[:, -n:]
            )
            metrics = {}
            for batch in x:
                boot = draws(batch, int(np.ceil(2 * n ** (1 / 3))), b, boot_rng)
                for w in (1, 7, 28):
                    cis = estimates(batch, w, rho, boot)
                    weights = window_weights(n, w)
                    err = np.sqrt(mean_variance(weights, persistence, sigma**2, kind))
                    cis["known_covariance"] = symmetric(
                        weights @ batch, err, critical(0.975, 0)
                    )
                    for method, ci in cis.items():
                        v = metrics.setdefault((w, method), np.zeros(4))
                        v += np.array(
                            [
                                ci.low <= 0 <= ci.high,
                                ci.high - ci.low,
                                ci.estimate,
                                ci.estimate**2,
                            ]
                        )
            for (w, method), v in metrics.items():
                p = v[0] / reps
                z = critical(0.975, 0)
                center = (p + z * z / (2 * reps)) / (1 + z * z / reps)
                half = (
                    z
                    * np.sqrt(p * (1 - p) / reps + z * z / (4 * reps * reps))
                    / (1 + z * z / reps)
                )
                summary.append(
                    {
                        "process": name,
                        "days": n,
                        "width": w,
                        "method": method,
                        "repetitions": reps,
                        "covered": int(v[0]),
                        "coverage": p,
                        "mc_se": np.sqrt(p * (1 - p) / reps),
                        "wilson_low": center - half,
                        "wilson_high": center + half,
                        "mean_width": v[1] / reps,
                        "bias": v[2] / reps,
                        "rmse": np.sqrt(v[3] / reps),
                        "bootstrap_draws": b,
                    }
                )
    pd.DataFrame(summary).to_csv(out / "coverage.csv", index=False)


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=1):
        fit = empirical(out)
        print(fit, flush=True)
        simulate(fit, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "results")
    run(p.parse_args().out)
