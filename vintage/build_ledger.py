"""Recreate dated UTC pairs for the long replay from verified public archives."""

import gzip
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from vintage.prepare import panel


def build(folder):
    spec = json.loads((HERE / "releases.json").read_text())
    frames = []
    for release in spec["releases"]:
        stamp = date.fromisoformat(release["created"][:10])
        paths = []
        for source in release["files"]:
            path = folder / source["file"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
                raise ValueError(path.name)
            paths.append(path)
        # Join week lags inside the same release, including when crossing a semester.
        d = panel(paths)
        first = date.fromisoformat(release["from"])
        end = date.fromisoformat(release["until"])
        if not first < end <= stamp or (
            release["kind"] == "initial"
            and (end - first != timedelta(days=28) or stamp < end + timedelta(days=7))
        ):
            raise ValueError(release)
        d = d.loc[(d.day >= first) & (d.day < end)].copy()
        frames.append(d.assign(stamp=stamp, kind=release["kind"]))
    raw = pd.concat(frames).sort_values(["kind", "day", "region"])
    if raw.duplicated(["kind", "region", "day"]).any():
        raise ValueError("Non-unique operator-day")
    return raw.to_csv(index=False, float_format="%.6f", lineterminator="\n").encode()


if __name__ == "__main__":
    raw = build(Path(sys.argv[1]))
    dest = HERE / "ledger.csv.gz"
    if "--check" in sys.argv:
        if gzip.decompress(dest.read_bytes()) != raw:
            raise SystemExit("ledger differs")
    else:
        dest.write_bytes(gzip.compress(raw, mtime=0))
    print(hashlib.sha256(raw).hexdigest())
