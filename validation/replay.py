"""Honest 28-day forecast comparisons on each possible calendar phase."""

import csv
import gzip
import itertools
import math
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent


def interval(past, alpha):
    vals = sorted(past)
    k = max(1, int((len(vals) + 1) * alpha / 2 + 1e-10))
    return vals[k - 1], vals[-k]


def compare(blocks):
    # Freeze the training set before 2023. Update online only after observed blocks close.
    train = [v for start, v in blocks if start + timedelta(days=28) <= date(2023, 1, 1)]
    history = list(train)
    alpha = 0.2
    scores = defaultdict(list)
    for start, y in blocks:
        if start.year < 2023:
            continue
        bounds = [
            interval(train, 0.2),
            interval(history, 0.2),
            interval(history[-24:], 0.2),
            interval(history[-24:], alpha),
        ]
        for method, (lo, hi) in enumerate(bounds):
            miss = max(0.0, lo - y, y - hi)
            scores[method].append((int(miss == 0), hi - lo, hi - lo + 10 * miss))
        alpha = max(0.10, min(0.4, alpha + 0.05 * (0.2 - int(miss > 0))))
        history.append(y)
    return {
        "train": len(train),
        "test": len(history) - len(train),
        "metrics": [
            [round(mean(x), 6) for x in zip(*s, strict=True)] for s in scores.values()
        ],
    }


def compute():
    raw = defaultdict(dict)
    with gzip.open(HERE.parent / "data/daily.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if float(r["peak"]) > 2000000:
                continue
            day = date.fromisoformat(r["day"][:10])
            assert r["region"] not in raw[day]
            raw[day][r["region"]] = (
                100 * (float(r["forecast_ae"]) - float(r["lag_ae"])) / float(r["load"])
            )
    regions = sorted(set().union(*(set(x) for x in raw.values())))
    assert len(regions) == 6
    common = {
        d: s
        for d, s in raw.items()
        if len(s) == 6 and all(math.isfinite(v) for v in s.values())
    }
    output = []
    for omit in ["None", *regions]:
        daily = {
            d: mean(v for k, v in s.items() if k != omit) for d, s in common.items()
        }
        for offset in range(28):
            blocks = []
            for yr in (2020, 2023):
                end = date(2023 if yr == 2020 else 2025, 1, 1)
                a = date(yr, 1, 1) + timedelta(days=offset)
                while a + timedelta(days=28) <= end:
                    dates = [a + timedelta(days=i) for i in range(28)]
                    obs = [daily[d] for d in dates if d in daily]
                    if len(obs) >= 24:
                        blocks.append((a, mean(obs)))
                    a += timedelta(days=28)
            assert all((b[0] - a[0]).days >= 28 for a, b in itertools.pairwise(blocks))
            result = compare(blocks)
            assert result["train"] >= 24 and result["test"] >= 12
            output.append({"omitted": omit, "offset": offset, **result})
    return {
        "methods": ["Frozen", "Expanding", "Last 24", "Adaptive 24"],
        "rows": output,
        "regions": regions,
        "days": len(common),
    }


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Compare with the committed result"
    )
    args = parser.parse_args()
    out = HERE / "results.json"
    result = json.dumps(compute(), indent=2, allow_nan=False, sort_keys=True) + "\n"
    if args.check:
        if out.read_text() != result:
            raise SystemExit("Results differ from the committed replay")
        print("Reproduced", out.name)
    else:
        out.write_text(result)
