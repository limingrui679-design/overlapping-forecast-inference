"""When would the 28-day bands have changed, and did the changes help?"""

import csv
import gzip
import hashlib
import json
import math
import sys
from collections import defaultdict
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from vintage.replay import STEP, blocks, interval, score

DAY = timedelta(days=1)
START = date(2025, 1, 1)
ORIGINS = [START + i * STEP for i in range(25)]
TRAIN = [date(2023, 1, 1) + i * STEP for i in range(26)]


def read():
    spec = json.loads((HERE / "releases.json").read_text())
    stamps = {
        date.fromisoformat(r["from"]): date.fromisoformat(r["created"][:10])
        for r in spec["releases"]
        if r["kind"] == "initial"
    }
    if sorted(stamps) != ORIGINS or any(
        a < t + STEP + 7 * DAY for t, a in stamps.items()
    ):
        raise ValueError("incomplete or premature release schedule")
    p = defaultdict(lambda: defaultdict(dict))
    with gzip.open(HERE / "ledger.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            d, a = map(date.fromisoformat, (row["day"], row["stamp"]))
            kind = row["kind"]
            if kind == "initial":
                t = START + ((d - START) // STEP) * STEP
                if a != stamps[t]:
                    raise ValueError("wrong vintage")
            elif kind == "seed":
                if a >= START:
                    raise ValueError("late training release")
            elif kind != "late" or a != date(2026, 12, 14):
                raise ValueError(row)
            series = p[row["region"]][kind]
            val = 100 * float(row["diff"]) / float(row["load"])
            if d >= a or d in series or not math.isfinite(val):
                raise ValueError(row)
            series[d] = val
    return p, stamps


def bounds(seed, observations, stamps, t):
    # Release dates, never the block's end date, determine eligibility.
    prior = [s for s, a in sorted(stamps.items()) if a < t and s + STEP <= t]
    admitted = [(s, y) for s in prior for y in blocks(observations, [s])]
    return interval((seed + [y for _, y in admitted])[-len(seed) :], 0.2), [
        s for s, _ in admitted
    ]


def evaluate(p, stamps):
    rows = []
    for region, data in sorted(p.items()):
        seed = blocks(data["seed"], TRAIN)[-24:]
        if len(seed) < 12:
            raise ValueError(region)
        fixed = interval(seed, 0.2)
        x, y = data["initial"], data["late"]
        for t in ORIGINS:
            live, hist = bounds(seed, x, stamps, t)
            # Isolate history revisions. Keep the set of released blocks and
            # original days, using the as-of value if a revised day is missing.
            patched = [
                mean(y.get(d, v) for d, v in x.items() if s <= d < s + STEP)
                for s in hist
            ]
            revised = interval((seed + patched)[-len(seed) :], 0.2)
            dx = {d for d in x if t <= d < t + STEP}
            dy = {d for d in y if t <= d < t + STEP}
            common = dx & dy
            rows.append(
                {
                    "region": region,
                    "origin": str(t),
                    "label_date": str(stamps[t]),
                    "seed_blocks": len(seed),
                    "updates": len(hist),
                    "last_release": str(stamps[hist[-1]]) if hist else None,
                    "days": len(common),
                    "initial_days": len(dx),
                    "late_days": len(dy),
                    "fixed": list(fixed),
                    "live": list(live),
                    "revised_history": list(revised),
                    "initial_all": mean(x[d] for d in dx) if len(dx) >= 24 else None,
                    "late_all": mean(y[d] for d in dy) if len(dy) >= 24 else None,
                    "early": mean(x[d] for d in common) if len(common) >= 24 else None,
                    "late": mean(y[d] for d in common) if len(common) >= 24 else None,
                }
            )
    return rows


def gain(r):
    return score(r["fixed"], r["late"])[0] - score(r["live"], r["late"])[0]


def worst_group(held, operators, count):
    # Keep the original pair weights. Scores and evaluation counts vary by grid.
    groups = {k: [gain(r) for r in held if r["region"] == k] for k in operators}
    pooled = {k: (sum(v), len(v)) for k, v in groups.items()}

    def retained(omit):
        sums, ns = zip(*(v for k, v in pooled.items() if k not in omit))
        return sum(sums) / sum(ns)

    masks = list(combinations(operators, count))
    worst = min(masks, key=retained)
    return {
        "removed": list(worst),
        "gain": round(retained(worst), 6),
        "tested": len(masks),
        "nonpositive": sum(retained(c) <= 0 for c in masks),
    }


def summary(rows):
    kept = [r for r in rows if r["late"] is not None]

    def metric(method, label):
        s, h = zip(*(score(r[method], r[label]) for r in rows if r[label] is not None))
        return {"score": round(mean(s), 6), "covered": sum(h), "n": len(h)}

    return {
        "eligible": len(kept),
        "distinct_vintages": sum(r["label_date"] != "2026-12-14" for r in kept),
        "excluded": len(rows) - len(kept),
        "support_changed": sum(
            not (r["days"] == r["initial_days"] == r["late_days"]) for r in rows
        ),
        "live_initial_all": metric("live", "initial_all"),
        "live_late_all": metric("live", "late_all"),
        "fixed_initial_all": metric("fixed", "initial_all"),
        "fixed_late_all": metric("fixed", "late_all"),
        "changed_labels": sum(abs(r["early"] - r["late"]) > 1e-9 for r in kept),
        "changed_history_bounds": sum(
            max(abs(a - b) for a, b in zip(r["live"], r["revised_history"])) > 1e-9
            for r in kept
        ),
        "live_coverage_flips": sum(
            score(r["live"], r["early"])[1] != score(r["live"], r["late"])[1]
            for r in kept
        ),
        **{
            m + "_" + v: metric(m, v)
            for m in ["fixed", "live", "revised_history"]
            for v in ["early", "late"]
        },
        "gain": round(mean(map(gain, kept)), 6),
    }


def run():
    rows = evaluate(*read())
    held = [r for r in rows if r["late"] is not None]
    omitted = {}
    for t in ORIGINS:
        retained = [r for r in held if r["origin"] != str(t)]
        omitted[str(t)] = round(mean(map(gain, retained)), 6)
    # With common calendar shocks, leave out all operators together.
    # Mask scoring only; a later prediction keeps its actual information set.
    seasons = {}
    for t in ORIGINS[:-2]:
        keep = [r for r in held if not str(t) <= r["origin"] < str(t + 3 * STEP)]
        seasons[str(t)] = round(mean(map(gain, keep)), 6)
    operators = sorted({r["region"] for r in held})
    regions = {k: mean(gain(r) for r in held if r["region"] == k) for k in operators}
    return {
        "ledger_sha256": hashlib.sha256(
            gzip.decompress((HERE / "ledger.csv.gz").read_bytes())
        ).hexdigest(),
        "summary": summary(rows),
        "distinct_only": summary([r for r in rows if r["label_date"] != "2026-12-14"]),
        "by_year": {
            yr: summary([r for r in rows if r["origin"].startswith(yr)])
            for yr in ("2025", "2026")
        },
        "by_region": {
            k: summary([r for r in rows if r["region"] == k])
            for k in sorted({r["region"] for r in rows})
        },
        "gain_excluding_origin": omitted,
        "gain_excluding_84_days": seasons,
        "equal_operator_gain": round(mean(regions.values()), 6),
        "worst_exclusions": [worst_group(held, operators, i) for i in (1, 2, 3)],
        "gain_excluding_operator": {
            k: round(mean(gain(r) for r in held if r["region"] != k), 6)
            for k in operators
        },
        "rows": rows,
    }


if __name__ == "__main__":
    result = run()
    dest = HERE / "sequence.json"
    if "--check" in sys.argv:
        if result != json.loads(dest.read_text()):
            raise SystemExit("sequence results differ")
    else:
        dest.write_text(json.dumps(result, indent=2) + "\n")
    print(result["summary"])
