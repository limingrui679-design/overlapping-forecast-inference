"""Replay screened EIA regions against the independently published dense-calendar estimates."""

import csv
import json
import sys

import numpy as np
import pandas as pd

from overlapci.calendar import calendar_interval
from overlapci.sparse import ar1_quadratic, window_weights
from tools.sources import ROOT


def main():
    raw = pd.read_csv(ROOT / "data/daily.csv.gz", parse_dates=["day"])
    raw = raw[(raw.day >= "2023-01-01") & (raw.peak <= 2_000_000)].copy()
    raw["loss"] = 100 * (raw.forecast_ae - raw.lag_ae) / raw.load
    wide = raw.pivot(index="day", columns="region", values="loss")
    wide["joint"] = wide.mean(axis=1, skipna=False)
    rho = json.loads((ROOT / "results/calibration.json").read_text())["rho"]
    old = (
        pd.read_csv(ROOT / "results/calendar.csv")
        .query("screened")
        .set_index(["region", "width"])
    )
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        (
            "region",
            "width",
            "dates",
            "calendar_span",
            "valid_windows",
            "artificial_if_compressed",
            "effective_independent_days_at_working_rho",
            "replicated_center_and_bounds",
        )
    )
    for region in wide:
        series = wide[region].dropna()
        for width in (1, 7, 28):
            fit = calendar_interval(series.index, series, width, rho=rho)
            pos, w, count = window_weights(series.index, width)
            archive = old.loc[(region, width)]
            np.testing.assert_allclose(
                [fit.center, fit.low, fit.high],
                archive[["center", "low", "high"]].astype(float),
                rtol=1e-10,
                atol=1e-10,
            )
            if count != archive.valid_windows:
                raise ValueError("historical window count changed")
            out.writerow(
                (
                    region,
                    width,
                    len(series),
                    fit.calendar_span,
                    count,
                    fit.artificial_windows_if_compressed,
                    f"{1 / ar1_quadratic(pos, w, rho):.4f}",
                    "yes",
                )
            )


if __name__ == "__main__":
    main()
