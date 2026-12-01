"""Reconstruct complete paired UTC-day forecast comparisons from ten public EIA files."""

import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REGIONS = ("CISO", "ERCO", "ISNE", "MISO", "NYIS", "PJM")
FIELDS = [
    "Balancing Authority",
    "UTC Time at End of Hour",
    "Demand Forecast (MW)",
    "Demand (MW)",
]


def prepare(folder, out):
    receipt = json.loads((ROOT / "data/sources.json").read_text())
    frames = []
    raw_rows = 0
    for f in receipt:
        path = folder / f["name"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
            raise ValueError(path.name)
        for chunk in pd.read_csv(path, usecols=FIELDS, thousands=",", chunksize=80000):
            raw_rows += len(chunk)
            sub = chunk[chunk[FIELDS[0]].isin(REGIONS)].copy()
            frames.append(sub)
    h = pd.concat(frames, ignore_index=True)
    h.columns = [
        {
            FIELDS[0]: "region",
            FIELDS[1]: "time",
            FIELDS[2]: "forecast",
            FIELDS[3]: "observed",
        }[c]
        for c in h
    ]
    h["time"] = pd.to_datetime(h.time, format="%m/%d/%Y %I:%M:%S %p") - pd.Timedelta(
        hours=1
    )
    h = h.drop_duplicates()
    if h.duplicated(["region", "time"]).any():
        raise ValueError("conflicting duplicate hour")
    for c in ["forecast", "observed"]:
        h[c] = pd.to_numeric(
            h[c].astype(str).str.replace(",", "", regex=False), errors="coerce"
        )
    past = h[["region", "time", "observed"]].rename(columns={"observed": "lag"})
    past["time"] += pd.Timedelta(days=7)
    h = h.merge(past, on=["region", "time"], how="left", validate="one_to_one")
    h = h[(h.forecast > 0) & (h.observed > 0) & (h.lag > 0)].copy()
    h["day"] = h.time.dt.date
    h["forecast_ae"] = (h.forecast - h.observed).abs()
    h["lag_ae"] = (h.lag - h.observed).abs()
    h["peak"] = h[["observed", "lag", "forecast"]].max(axis=1)
    g = h.groupby(["region", "day"], as_index=False).agg(
        hours=("time", "size"),
        load=("observed", "sum"),
        forecast_ae=("forecast_ae", "sum"),
        lag_ae=("lag_ae", "sum"),
        peak=("peak", "max"),
    )
    g = g[g.hours == 24].sort_values(["region", "day"])
    out.mkdir(parents=True, exist_ok=True)
    payload = g.to_csv(index=False, lineterminator="\n", float_format="%.3f").encode()
    (out / "daily.csv.gz").write_bytes(gzip.compress(payload, mtime=0))
    coverage = {
        "raw_rows": raw_rows,
        "source_files": len(receipt),
        "matched_hours": len(h),
        "complete_region_days": len(g),
        "primary_excluded_extreme_days": int((g.peak > 2_000_000).sum()),
        "content_sha256": hashlib.sha256(payload).hexdigest(),
    }
    (out / "coverage.json").write_text(
        json.dumps(coverage, indent=2, sort_keys=True) + "\n"
    )
    print(coverage)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--raw", type=Path, default=ROOT / ".cache/raw")
    p.add_argument("--out", type=Path, default=ROOT / "data")
    p.add_argument("--fetch", action="store_true")
    a = p.parse_args()
    if a.fetch:
        a.raw.mkdir(parents=True, exist_ok=True)
        for f in json.loads((ROOT / "data/sources.json").read_text()):
            if not (a.raw / f["name"]).exists():
                subprocess.run(
                    [
                        "curl",
                        "-fsSL",
                        "--retry",
                        "3",
                        f["url"],
                        "-o",
                        str(a.raw / f["name"]),
                    ],
                    check=True,
                )
    prepare(a.raw, a.out)
