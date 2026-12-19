"""Build compact, dated loss panels from pinned PUDL EIA-930 archives."""

import gzip
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from transfer.prepare import FIELDS, REGIONS


def panel(files):
    frames = []
    for path in files:
        with ZipFile(path) as z:
            (name,) = [s for s in z.namelist() if s.endswith("-balance.csv")]
            with z.open(name) as f:
                df = pd.read_csv(f, usecols=FIELDS, dtype=str)
                frames.append(df.loc[df[FIELDS[0]].isin(REGIONS), FIELDS])
    df = pd.concat(frames).drop_duplicates()
    df.columns = ["region", "hour", "forecast", "actual"]
    df["hour"] = pd.to_datetime(df.hour, format="%m/%d/%Y %I:%M:%S %p") - pd.Timedelta(
        hours=1
    )
    for col in ["forecast", "actual"]:
        df[col] = pd.to_numeric(
            df[col].str.replace(",", "", regex=False), errors="coerce"
        )
    lag = df[["region", "hour", "actual"]].rename(columns={"actual": "baseline"})
    lag["hour"] += pd.Timedelta(days=7)
    df = df.merge(lag, on=["region", "hour"], validate="1:1")
    df = df.loc[
        df[["forecast", "actual", "baseline"]].gt(0).all(axis=1)
        & df[["forecast", "actual", "baseline"]].le(2_000_000).all(axis=1)
    ].copy()
    df["day"] = df.hour.dt.date
    df["diff"] = (df.forecast - df.actual).abs() - (df.baseline - df.actual).abs()
    g = (
        df.groupby(["region", "day"])
        .agg(n=("hour", "size"), diff=("diff", "sum"), load=("actual", "sum"))
        .reset_index()
    )
    return g.loc[g.n == 24, ["region", "day", "diff", "load"]]


def build(folder):
    groups = {}
    for item in json.loads((HERE / "sources.json").read_text()):
        path = folder / item["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(path.name)
        groups.setdefault(item["archived"], []).append(path)
    data = pd.concat(
        [panel(files).assign(archive=stamp) for stamp, files in groups.items()]
    )
    return data.to_csv(index=False, float_format="%.6f", lineterminator="\n").encode()


if __name__ == "__main__":
    raw = build(Path(sys.argv[1]))
    dest = HERE / "panel.csv.gz"
    if "--check" in sys.argv:
        if gzip.decompress(dest.read_bytes()) != raw:
            raise SystemExit("panel differs")
    else:
        dest.write_bytes(gzip.compress(raw, mtime=0))
    print(hashlib.sha256(raw).hexdigest())
