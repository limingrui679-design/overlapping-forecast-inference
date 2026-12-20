"""When does a newer NYISO file improve on its predecessor and the same UTC hour last week?"""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

from overlapci import calendar_interval

HERE = Path(__file__).resolve().parent
EAST = ZoneInfo("America/New_York")
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
METHODS = ("forecast", "prior", "week")
YEARS = (2024, 2025)
RHO = json.loads((HERE.parent / "results/calibration.json").read_text())["rho"]


def midnight(day):
    return datetime.combine(day, datetime.min.time(), tzinfo=EAST).astimezone(UTC)


def read(path=HERE / "hours.csv.gz", years=YEARS, *, with_eia=True):
    ledger = {}
    days = defaultdict(list)
    with gzip.open(path, "rt") as f:
        for row in csv.DictReader(f):
            hour = datetime.fromisoformat(row["utc"]).astimezone(UTC)
            day = hour.astimezone(EAST).date()
            if hour in ledger:
                raise ValueError("Duplicate UTC hour")
            ledger[hour] = row
            row["load"] = Decimal(row["load"])
            row["load_clock"] = datetime.fromisoformat(row["load_clock"])
            if row["load"] <= 0 or row["load_clock"] < hour + HOUR:
                raise ValueError(f"Invalid realised load {hour}")
            if day.year not in years:
                continue
            forecasts = ("forecast", "prior")
            if with_eia:
                forecasts += ("eia_forecast", "eia_load")
            for k in forecasts:
                row[k] = int(row[k])
            for k in ("file_clock", "prior_clock"):
                row[k] = datetime.fromisoformat(row[k])
            past = ledger[hour - 7 * DAY]
            row["week"] = past["load"]
            row["week_clock"] = past["load_clock"]
            if min(row[k] for k in METHODS) <= 0:
                raise ValueError(f"Invalid predictor {hour}")
            days[day].append(row)
    for day, rows in days.items():
        if len(rows) * HOUR != midnight(day + DAY) - midnight(day):
            raise ValueError(f"Incomplete local day {day}")
        if any(len({r[k] for r in rows}) != 1 for k in ("file_clock", "prior_clock")):
            raise ValueError(f"Mixed issues {day}")
    return dict(days)


def flags(day, rows, delay=0):
    """The clock gate cannot consult the target load or either EIA field."""
    current = rows[0]["file_clock"]
    previous = rows[0]["prior_clock"]
    reasons = []
    if current.date() != day - DAY or current.astimezone(
        UTC
    ) + delay * HOUR >= midnight(day):
        reasons.append("current")
    if (
        previous.date() != day - 2 * DAY
        or previous.astimezone(UTC) + delay * HOUR >= current
    ):
        reasons.append("prior")
    if any(r["week_clock"].astimezone(UTC) + delay * HOUR >= current for r in rows):
        reasons.append("week")
    return reasons


def losses(rows, methods=METHODS, outcome="load"):
    total = sum(r[outcome] for r in rows)
    return {
        m: float(100 * sum(abs(r[m] - r[outcome]) for r in rows) / total)
        for m in methods
    }


def score(valid):
    values = {d: losses(r) for d, r in valid.items()}
    # A gap breaks a window. Never compress the calendar after screening.
    windows = [[d + i * DAY for i in range(7)] for d in valid if d + 6 * DAY in valid]
    windows = [w for w in windows if all(t in values for t in w)]
    answer = {
        "days": len(values),
        "hours": sum(map(len, valid.values())),
        "seven_day_windows": len(windows),
        "mean_daily_error_pct": {
            k: round(mean(v[k] for v in values.values()), 6) for k in METHODS
        },
    }
    for key in ("prior", "week"):
        diffs = {d: v["forecast"] - v[key] for d, v in values.items()}
        weekly = [mean(diffs[t] for t in w) for w in windows]
        ordered = sorted(diffs)
        fit = calendar_interval(ordered, [diffs[d] for d in ordered], 7, rho=RHO)
        if (
            fit.valid_windows != len(weekly)
            or abs(float(fit.center) - mean(weekly)) > 1e-9
        ):
            raise ValueError("Calendar weights disagree with direct weekly averages")
        answer["vs_" + key] = {
            "daily_difference_pp": round(mean(diffs.values()), 6),
            "days_better": sum(g < 0 for g in diffs.values()),
            "windows_better": sum(g < 0 for g in weekly),
            "weekly_difference_pp": round(mean(weekly), 6),
            "weekly_working_interval_pp": [
                round(float(x), 6) for x in (fit.low, fit.high)
            ],
            "artificial_windows_if_compressed": fit.artificial_windows_if_compressed,
            "worst_window_difference_pp": round(max(weekly), 6),
        }
    return answer


def year_summary(days):
    hours = [r for block in days.values() for r in block]
    excluded = {str(d): flags(d, rows) for d, rows in days.items() if flags(d, rows)}
    strict = {d: r for d, r in days.items() if str(d) not in excluded}
    missing = {
        str(d): dict(
            Counter(k for r in rows for k in ("eia_forecast", "eia_load") if r[k] <= 0)
        )
        for d, rows in days.items()
        if any(min(r["eia_forecast"], r["eia_load"]) <= 0 for r in rows)
    }
    joint = {d: r for d, r in strict.items() if str(d) not in missing}
    federal = [
        losses(r, ("eia_forecast", "prior", "week"), "eia_load") for r in joint.values()
    ]
    return {
        "operator_hours": len(hours),
        "operator_days": len(days),
        "eia_forecast_exact": sum(r["forecast"] == r["eia_forecast"] for r in hours),
        "eia_forecast_nonpositive": sum(r["eia_forecast"] <= 0 for r in hours),
        "eia_load_rounded_match": sum(round(r["load"]) == r["eia_load"] for r in hours),
        "eia_load_nonpositive": sum(r["eia_load"] <= 0 for r in hours),
        "eia_incomplete_days": missing,
        "clock_exclusions": excluded,
        "strict": score(strict),
        "extra_eight_hours": score(
            {d: r for d, r in days.items() if not flags(d, r, 8)}
        ),
        "extra_sixteen_hours": score(
            {d: r for d, r in days.items() if not flags(d, r, 16)}
        ),
        "matched": score(joint),
        "matched_eia_outcome_pct": {
            k: round(mean(loss[k] for loss in federal), 6) for k in federal[0]
        },
    }


def report(days):
    return {
        "working_rho": RHO,
        "transfer_manifest_sha256": hashlib.sha256(
            (HERE.parent / "transfer/sources.json").read_bytes()
        ).hexdigest(),
        "source_manifest_sha256": hashlib.sha256(
            (HERE / "sources.json").read_bytes()
        ).hexdigest(),
        "ledger_sha256": hashlib.sha256(
            gzip.decompress((HERE / "hours.csv.gz").read_bytes())
        ).hexdigest(),
        "years": {
            str(y): year_summary({d: r for d, r in days.items() if d.year == y})
            for y in YEARS
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    result = json.dumps(report(read()), indent=2, sort_keys=True) + "\n"
    path = HERE / "results.json"
    if parser.parse_args().check:
        if result != path.read_text():
            raise SystemExit("NYISO results differ")
    else:
        path.write_text(result)
    print("NYISO: two years replayed")
