"""Separate information available at each origin from subsequent revisions."""

import csv
import gzip
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from validation.replay import interval

STEP = timedelta(days=28)
START = date(2026, 7, 10)
TRAIN_END = date(2026, 7, 1)


def load():
    panel = defaultdict(lambda: defaultdict(dict))
    with gzip.open(HERE / "panel.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            archive, day = map(date.fromisoformat, (row["archive"], row["day"]))
            data = panel[archive][row["region"]]
            if day >= archive or day in data:
                raise ValueError(row)
            data[day] = 100 * float(row["diff"]) / float(row["load"])
    return panel


def days(data, start):
    return {d for d in data if start <= d < start + STEP}


def blocks(data, starts):
    return [
        mean(data[d] for d in subset)
        for s in starts
        if len(subset := days(data, s)) >= 24
    ]


def predict(panel, region, t):
    past = sorted(a for a in panel if a < t)
    base = blocks(
        panel[past[0]][region], [TRAIN_END - i * STEP for i in range(12, 0, -1)]
    )
    if len(base) < 9:
        raise ValueError(region)
    recent = blocks(
        panel[past[-1]].get(region, {}),
        [
            START + i * STEP
            for i in range((t - START) // STEP)
            if START + (i + 1) * STEP <= past[-1]
        ],
    )
    return (
        past[-1],
        len(recent),
        interval(base, 0.2),
        interval((base + recent)[-len(base) :], 0.2),
    )


def score(bounds, y):
    lo, hi = bounds
    return hi - lo + 10 * max(lo - y, y - hi, 0), lo <= y <= hi


def run():
    p = load()
    seed, *early, late = sorted(p)
    rows = []
    for i, a in enumerate(early):
        t = START + i * STEP
        assert t + STEP <= a
        for r in sorted(p[seed]):
            stamp, n, fixed, rolling = predict(p, r, t)
            x, z = p[a].get(r, {}), p[late].get(r, {})
            common = days(x, t) & days(z, t)
            if len(common) < 24:
                continue
            rows.append(
                {
                    "region": r,
                    "start": str(t),
                    "available": str(stamp),
                    "updates": n,
                    "early_date": str(a),
                    "days": len(common),
                    "fixed": list(fixed),
                    "rolling": list(rolling),
                    "early": mean(x[d] for d in common),
                    "late": mean(z[d] for d in common),
                }
            )
    summary = {
        "pairs": len(rows),
        "updated": sum(row["updates"] > 0 for row in rows),
        "revised": sum(abs(row["early"] - row["late"]) > 1e-9 for row in rows),
    }
    for method in ["fixed", "rolling"]:
        for label in ["early", "late"]:
            scores, hits = zip(*(score(row[method], row[label]) for row in rows))
            summary[method + "_" + label] = {
                "covered": sum(hits),
                "score": round(mean(scores), 5),
            }
        summary[method + "_flips"] = sum(
            score(row[method], row["early"])[1] != score(row[method], row["late"])[1]
            for row in rows
        )

    # All operators share weather and calendar shocks. Omit a whole period at once.
    def gain(row):
        return (
            score(row["fixed"], row["late"])[0] - score(row["rolling"], row["late"])[0]
        )

    summary["gain_excluding_start"] = {
        t: round(mean(gain(r) for r in rows if r["start"] != t), 5)
        for t in sorted({r["start"] for r in rows})
    }
    return {"summary": summary, "rows": rows}


if __name__ == "__main__":
    result = run()
    path = HERE / "results.json"
    if "--check" in sys.argv:
        if json.loads(path.read_text()) != result:
            raise SystemExit("archive scores differ")
    else:
        path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["summary"])
