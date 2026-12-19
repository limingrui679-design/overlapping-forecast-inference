"""Reproduce a full year of UK clock-matched national load forecasts offline."""

import argparse
import csv
import gzip
import io
import json
from collections import defaultdict
from datetime import date
from math import sqrt
from statistics import mean

from gb_clock.build import (
    DAY,
    DAYS,
    HALF,
    HERE,
    LABEL,
    LICENCE,
    clock,
    local,
    periods,
    sha,
)

HOURS = (16, 19, 22)
KEYS = ("16", "19", "22", "week")


def read(key, pins):
    raw = gzip.decompress((HERE / (key + ".csv.gz")).read_bytes())
    if sha(raw) != pins["projection_sha256"][key]:
        raise ValueError("Unexpected " + key + " data")
    rows = csv.reader(io.StringIO(raw.decode()))
    next(rows)
    return rows


def ledgers(pins):
    choices = defaultdict(dict)
    loads = {}
    incomplete = 0
    for d, issue, *period in read("editions", pins):
        day = date.fromisoformat(d)
        stamp = clock(issue)
        n = periods(day)
        if (
            len(period) != 50
            or any(period[n:])
            or stamp in choices[day]
            or not local(day - DAY) <= stamp < local(day)
        ):
            raise ValueError((d, issue))
        if not all(period[:n]):
            incomplete += 1
            continue
        values = tuple(map(int, period[:n]))
        if min(values) <= 0:
            raise ValueError("Nonpositive forecast")
        choices[day][stamp] = values
    for begin, issue, mw in read("outturn", pins):
        t, stamp = clock(begin), clock(issue)
        if stamp < t + HALF or int(mw) <= 0:
            raise ValueError("Invalid outturn")
        if t not in loads or stamp < loads[t][0]:
            loads[t] = stamp, int(mw)
    return choices, loads, incomplete


def choose(day, issues, hour):
    """Pick one complete vintage before inspecting any outcome."""
    cutoff = local(day - DAY, hour)
    return max((t for t in issues if cutoff - 6 * HALF <= t <= cutoff), default=None)


def score_day(day, issues, loads):
    selected = {str(h): choose(day, issues, h) for h in HOURS}
    if None in selected.values():
        return None, "no complete issue in window"
    stamps = [local(day) + p * HALF for p in range(periods(day))]
    if any(t not in loads or t - 7 * DAY not in loads for t in stamps):
        return None, "missing outturn"
    history = [loads[t - 7 * DAY] for t in stamps]
    if any(when >= min(selected.values()) for when, _ in history):
        return None, "prior week not yet published"
    predictions = {k: issues[t] for k, t in selected.items()}
    predictions["week"] = [mw for _, mw in history]
    current = [loads[t][1] for t in stamps]
    error = {
        k: sum(abs(a - b) for a, b in zip(v, current, strict=True))
        for k, v in predictions.items()
    }
    return {
        "published_utc": {k: t.isoformat() for k, t in selected.items()},
        "periods": len(stamps),
        "load_sum": sum(current),
        "absolute_error_sums": error,
    }, None


def loss(r, k):
    return 100 * r["absolute_error_sums"][k] / r["load_sum"]


def summarize(rows):
    return {
        "days": len(rows),
        "periods": sum(r["periods"] for r in rows),
        "mean_daily_error_pct": {
            k: round(mean(loss(r, k) for r in rows), 6) for k in KEYS
        },
        "last_better_days": sum(loss(r, "22") < loss(r, "16") for r in rows),
        "equal_days": sum(loss(r, "22") == loss(r, "16") for r in rows),
    }


def working_band(values, lag):
    """Bartlett HAC on calendar-indexed seven-day means. Gaps stay in place."""
    mu = mean(values.values())
    z = {d: x - mu for d, x in values.items()}
    meat = sum(x * x for x in z.values())
    for k in range(1, lag + 1):
        meat += (
            2
            * (1 - k / (lag + 1))
            * sum(x * z.get(d - k * DAY, 0) for d, x in z.items())
        )
    delta = 1.96 * sqrt(max(meat, 0)) / len(values)
    return [round(mu - delta, 6), round(mu + delta, 6)]


def weekly(daily):
    values = {
        d: mean(daily[d + i * DAY] for i in range(7))
        for d in daily
        if all(d + i * DAY in daily for i in range(7))
    }
    return {
        "windows": len(values),
        "last_better_windows": sum(x < 0 for x in values.values()),
        "difference_pp": round(mean(values.values()), 6),
        "working_95_pp": {str(k): working_band(values, k) for k in (7, 14, 28)},
    }


def evaluate():
    raw = (HERE / "sources.json").read_bytes()
    pins = json.loads(raw)
    choices, loads, incomplete = ledgers(pins)
    selected = {}
    dropped = {}
    for day in DAYS:
        row, reason = score_day(day, choices[day], loads)
        if reason:
            dropped[str(day)] = reason
        else:
            selected[day] = row
    differences = {d: loss(r, "22") - loss(r, "16") for d, r in selected.items()}
    omitted = [
        mean(x for d, x in differences.items() if d.month != m) for m in range(1, 13)
    ]
    quarters = {
        str(i): summarize(
            [r for d, r in selected.items() if (d.month - 1) // 3 + 1 == i]
        )
        for i in range(1, 5)
    }
    ages = {
        d: {
            k: (local(d - DAY, int(k)) - clock(t)).total_seconds() / 60
            for k, t in r["published_utc"].items()
        }
        for d, r in selected.items()
    }
    fresh = [r for d, r in selected.items() if max(ages[d].values()) <= 30]
    results = {
        "attribution": LABEL,
        "licence": LICENCE,
        "source_lock_sha256": sha(raw),
        "publication_windows": len(pins["files"]),
        "complete_issues": sum(map(len, choices.values())),
        "incomplete_issues": incomplete,
        "excluded_days": dropped,
        "age_range_minutes": {
            str(h): [int(f(a[str(h)] for a in ages.values())) for f in (min, max)]
            for h in HOURS
        },
        "fresh_30_minutes": summarize(fresh),
        "unchanged_profiles": sum(
            choices[d][clock(r["published_utc"]["16"])]
            == choices[d][clock(r["published_utc"]["22"])]
            for d, r in selected.items()
        ),
        "last_minus_middle_weekly": weekly(
            {d: loss(r, "22") - loss(r, "19") for d, r in selected.items()}
        ),
        "annual": summarize(list(selected.values())),
        "quarters": quarters,
        "last_minus_first_daily_pp": round(mean(differences.values()), 6),
        "drop_one_month_daily_range_pp": [round(f(omitted), 6) for f in (min, max)],
        "last_minus_first_weekly": weekly(differences),
        "last_minus_week_weekly": weekly(
            {d: loss(r, "22") - loss(r, "week") for d, r in selected.items()}
        ),
    }
    return {
        "results": results,
        "daily": {
            "attribution": LABEL,
            "licence": LICENCE,
            "delivery_dates": {str(d): r for d, r in selected.items()},
        },
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    for name, data in evaluate().items():
        expected = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        path = HERE / (name + ".json")
        if args.check:
            if expected != path.read_text():
                raise SystemExit("Replay changed: " + name)
        else:
            path.write_text(expected)
    print("Replayed the 2025 GB demand calendar")


if __name__ == "__main__":
    main()
