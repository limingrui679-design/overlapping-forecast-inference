"""Cross-check reported interval coverage, the original source projection and the ragged-calendar estimand."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from overlapci import window_weights
from tools.sources import ROOT


def check(out):
    dat = ROOT / "data/daily.csv.gz"
    a = json.loads((ROOT / "data/coverage.json").read_text())
    assert (
        hashlib.sha256(gzip.decompress(dat.read_bytes())).hexdigest()
        == a["content_sha256"]
    )
    raw = pd.read_csv(dat, parse_dates=["day"])
    assert not raw.duplicated(["region", "day"]).any() and raw.hours.eq(24).all()
    f = json.loads((out / "calibration.json").read_text())
    assert f["end"] < "2023-01-01" and 0.0 < f["rho"] < 1
    sim = pd.read_csv(out / "coverage.csv")
    assert len(sim) == 5 * 2 * 3 * 6 and sim.repetitions.eq(1000).all()
    assert (sim.covered / sim.repetitions - sim.coverage).abs().max() < 1e-12
    np.testing.assert_allclose(
        sim.mc_se, np.sqrt(sim.coverage * (1 - sim.coverage) / sim.repetitions)
    )
    assert (
        (sim.wilson_low <= sim.coverage + 1e-12).all()
        and (sim.coverage <= sim.wilson_high + 1e-12).all()
        and (sim.mean_width >= 0).all()
    )
    obs = pd.read_csv(out / "observed.csv")
    assert len(obs) == 2 * 7 * 3 * 5
    ca = pd.read_csv(out / "calendar.csv")
    assert len(ca) == 2 * 7 * 3
    for flag in (True, False):
        t = raw[
            (raw.day >= "2023-01-01") & ((raw.peak <= 2e6) if flag else True)
        ].copy()
        t["delta"] = 100 * (t.forecast_ae - t.lag_ae) / t.load
        wide = t.pivot(index="day", columns="region", values="delta")
        wide["joint"] = wide.mean(axis=1, skipna=False)
        wide = wide.reindex(pd.date_range(wide.index.min(), wide.index.max(), freq="D"))
        for row in ca[ca.screened == flag].itertuples():
            roll = (
                wide[row.region]
                .rolling(row.width, min_periods=row.width)
                .mean()
                .dropna()
            )
            assert (
                len(roll) == row.valid_windows and abs(roll.mean() - row.center) < 1e-9
            )
            assert (
                wide[row.region].notna().sum() - row.width + 1 - len(roll)
                == row.artificial_windows_if_compressed
            )
        for row in obs[
            (obs.screened == flag) & (obs.method == "iid_windows")
        ].itertuples():
            x = wide.loc[row.start : row.end, row.region]
            assert x.notna().all() and len(x) == row.run_days
            assert abs(window_weights(len(x), row.width) @ x - row.estimate) < 1e-8
    gap = pd.read_csv(out / "calendar-simulation.csv")
    assert (
        len(gap) == 9
        and (gap.covered / gap.repetitions - gap.known_covariance_coverage).abs().max()
        < 1e-12
    )
    print(
        "Verified 180 coverage cells, 210 observed intervals, 42 calendar estimates and nine missing-calendar simulations."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "results")
    check(p.parse_args().out)
