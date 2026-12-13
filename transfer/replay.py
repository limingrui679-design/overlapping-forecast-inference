"""Cross-geography interval replay with delayed local feedback and phase-balanced scores."""

import csv
import gzip
import hashlib
import io
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from validation.replay import interval

START = date(2025, 1, 1)
END = date(2026, 7, 1)
DAY = timedelta(days=1)
WIDTH = 28 * DAY
METHODS = [
    "Source",
    "Local frozen",
    "Rolling local",
    "Shrinkage",
    "Shifted",
    "Envelope",
]


def read(folder):
    payload = gzip.decompress((folder / "daily.csv.gz").read_bytes())
    assert (
        hashlib.sha256(payload).hexdigest()
        == json.loads((folder / "coverage.json").read_text())["content_sha256"]
    )
    out = defaultdict(dict)
    for r in csv.DictReader(io.StringIO(payload.decode())):
        t = date.fromisoformat(r["day"])
        if float(r["peak"]) > 2000000:
            continue
        region = out[r["region"]]
        assert t not in region and int(r["hours"]) == 24
        region[t] = (
            100 * (float(r["forecast_ae"]) - float(r["lag_ae"])) / float(r["load"])
        )
    return out


def blocks(daily, first, end, offset):
    t = first + offset * DAY
    out = []
    while t + WIDTH <= end:
        v = [daily[t + i * DAY] for i in range(28) if t + i * DAY in daily]
        if len(v) >= 24:
            out.append((t, mean(v)))
        t += WIDTH
    return out


def bound(history, start, delay, anchor):
    cutoff = start - delay * DAY
    known = [y for t, y in history if t + WIDTH <= cutoff][-24:]
    assert len(known) >= 10
    local = interval(known, 0.2)
    # A fixed 12-block source prior, averaging interval endpoints (quantile shrinkage).
    weight = len(known) / (12 + len(known))
    hybrid = tuple(
        weight * b + (1 - weight) * a for a, b in zip(anchor, local, strict=True)
    )
    # Exploratory drift check. Only completed labels may move the historical band.
    shift = median(known[-4:]) - median(known)
    translated = (local[0] + shift, local[1] + shift)
    union = (min(local[0], translated[0]), max(local[1], translated[1]))
    return local, hybrid, translated, union


def evaluate(daily, offset, anchor, delay):
    past = blocks(daily, date(2023, 1, 1), START, offset)
    future = blocks(daily, START, END, offset)
    assert len(future) >= 12 and all(
        b[0] - a[0] >= WIDTH for a, b in pairwise(past + future)
    )
    fixed = bound(past, START, delay, anchor)[0]
    metrics = defaultdict(list)
    for i, (t, y) in enumerate(future):
        rolling, blend, translated, union = bound(past + future[:i], t, delay, anchor)
        assert (rolling, blend, translated, union) == bound(
            past
            + [
                (s, v if s + WIDTH + delay * DAY <= t else v + 12345) for s, v in future
            ],
            t,
            delay,
            anchor,
        )
        for j, (low, high) in enumerate(
            (anchor, fixed, rolling, blend, translated, union)
        ):
            assert low <= high
            miss = max(0, low - y, y - high)
            metrics[j].append((int(miss == 0), high - low, high - low + 10 * miss))
    return {
        "blocks": len(future),
        "stats": [
            [round(mean(c), 7) for c in zip(*v, strict=True)] for v in metrics.values()
        ],
    }


def macro(records):
    return [
        [round(mean(z["stats"][i][j] for z in records), 6) for j in range(3)]
        for i in range(len(METHODS))
    ]


def compute(args):
    old = read(ROOT / "data")
    current = read(HERE)
    new = sorted(set(current) - set(old))
    assert len(new) == 8 and len(old) == 6
    paired = 0
    for region, days in old.items():
        for day, value in days.items():
            if date(2023, 1, 8) <= day < START:
                assert current[region][day] == value
                paired += 1
    rows = []
    for phase in range(28):
        historical = [
            y
            for d in old.values()
            for _, y in blocks(d, date(2020, 1, 1), date(2023, 1, 1), phase)
        ]
        anchor = interval(historical, 0.2)
        for reg, d in sorted(current.items()):
            for lag in (0, 28, 84):
                rows.append(
                    {
                        "region": reg,
                        "phase": phase,
                        "lag": lag,
                        **evaluate(d, phase, anchor, lag),
                    }
                )
    panels = []
    for label, cohort in [("Unseen", new), ("Original", sorted(old))]:
        for lag in (28, 0, 84):
            subset = [s for s in rows if s["region"] in cohort and s["lag"] == lag]
            by_region = {
                reg: macro([t for t in subset if t["region"] == reg]) for reg in cohort
            }
            leave = [macro([t for t in subset if t["region"] != reg]) for reg in cohort]
            panels.append(
                {
                    "name": label,
                    "lag": lag,
                    "summary": macro(subset),
                    "regions": by_region,
                    "score_range": [
                        [fn(row[i][2] for row in leave) for fn in (min, max)]
                        for i in range(len(METHODS))
                    ],
                    "count": [
                        min(t["blocks"] for t in subset),
                        max(t["blocks"] for t in subset),
                    ],
                }
            )
    return {
        "methods": METHODS,
        "matched_days": paired,
        "new": new,
        "reference": sorted(old),
        "rows": panels,
        "grid": rows,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    value = compute(args)
    path = Path(__file__).resolve().parent / "results.json"
    body = json.dumps(value, indent=2, allow_nan=False) + "\n"
    if args.check:
        if json.loads(path.read_text()) != value:
            raise ValueError("Computed results differ from the archive")
    else:
        path.write_text(body)
    print("Verified", len(value["rows"]), "comparisons")
