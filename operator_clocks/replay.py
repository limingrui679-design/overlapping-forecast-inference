"""Contrast operator timestamps, federal reports and realised hourly demand."""

import argparse
import csv
import gzip
import io
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from statistics import mean

from operator_clocks.build import (
    CENTRAL,
    DAY,
    EAST,
    HERE,
    HOUR,
    TX_DAYS,
    TX_URL,
    digest,
    put,
    texas_docs,
    utc,
)
from overlapci import calendar_interval

RHO = json.loads((HERE.parent / "results/calibration.json").read_text())["rho"]


def rows(name, locks):
    content = gzip.decompress((HERE / (name + ".csv.gz")).read_bytes())
    if digest(content) != locks["ledger_sha256"][name]:
        raise ValueError(name)
    return csv.DictReader(io.StringIO(content.decode()))


def err(block, key, target="load"):
    return float(
        100
        * sum(abs(row[key] - row[target]) for row in block)
        / sum(row[target] for row in block)
    )


def rounded(x):
    return round(float(x), 6)


def check_texas(row, dates):
    t, fc, y, lag = (
        utc(row[k]) for k in ("begin", "published", "load_published", "week_published")
    )
    if any(
        (code, stamp) not in dates
        for code, stamp in [(12312, fc), (13101, lag), (13101, y)]
    ):
        raise ValueError("Missing operator timestamp")
    delivery = t.astimezone(CENTRAL)
    issue = fc.astimezone(CENTRAL)
    if (
        delivery.date() not in TX_DAYS
        or issue.date() + DAY != delivery.date()
        or not lag < fc < t < t + HOUR <= y
    ):
        raise ValueError("Unordered issue times")
    if (
        lag.astimezone(CENTRAL).date() + 6 * DAY != delivery.date()
        or y.astimezone(CENTRAL).date() != delivery.date() + DAY
    ):
        raise ValueError("Wrong load dates")
    return delivery, issue


def texas(data, locks):
    for code in (12312, 13101):
        content = gzip.decompress((HERE / f"ercot{code}.json.gz").read_bytes())
        if digest(content) != locks["texas_catalog_sha256"][TX_URL + str(code)]:
            raise ValueError("Catalog changed")
    docs = texas_docs()
    dates = {(int(x["ReportTypeID"]), utc(x["PublishDate"])) for x in docs}
    if (
        set(locks["texas_zip_sha256"]) != {d["DocID"] for d in docs}
        or len(dates) != 130
    ):
        raise ValueError("Source IDs")
    observations = {}
    groups = defaultdict(dict)
    for row in data:
        t, issued = check_texas(row, dates)
        if issued.minute != 30 or t.minute != 0:
            raise ValueError("Unexpected minute")
        nums = {k: Decimal(row[k]) for k in ("forecast", "load", "week")}
        pair = (nums["load"], nums["week"])
        if min(nums.values()) <= 0 or observations.setdefault(t, pair) != pair:
            raise ValueError("Unmatched demand")
        put(groups[t.date(), issued.hour], t.hour, nums)
    if (
        len(groups) != 120
        or len(observations) != 120
        or not all(len(g) == 24 for g in groups.values())
    ):
        raise ValueError("Expected 24 issues × 24 targets × five dates")
    records = {}
    for day in TX_DAYS:
        losses = {
            f"{h:02}:30": err(groups[day, h].values(), "forecast") for h in range(24)
        }
        losses["week"] = err(groups[day, 0].values(), "week")
        records[str(day)] = losses
    return {
        "distinct_targets": len(observations),
        "issues": len(groups),
        "target_issue_pairs": sum(map(len, groups.values())),
        "mean_daily_error_pct": {
            k: rounded(mean(row[k] for row in records.values())) for k in losses
        },
        "last_beats_first_days": sum(r["23:30"] < r["00:30"] for r in records.values()),
        "daily_error_pct": {
            day: {k: rounded(v) for k, v in r.items()} for day, r in records.items()
        },
    }


def admissible(stamp, begin):
    return (
        stamp is not None
        and stamp.astimezone(EAST).date() + DAY == begin.astimezone(EAST).date()
        and stamp < begin
    )


def year_blocks(groups):
    calendar = {}
    for day, block in groups.items():
        start = datetime.combine(day, datetime.min.time(), tzinfo=EAST)
        end = datetime.combine(day + DAY, datetime.min.time(), tzinfo=EAST)
        if len(block) * HOUR != end.astimezone(UTC) - start.astimezone(UTC):
            raise ValueError(day)
        if all(
            r["prior"] is not None and r["week"] is not None and r["load"] is not None
            for r in block
        ):
            calendar[day] = block
    return calendar


def compare(days):
    methods = ("prior", "eia_forecast", "week")
    values = {day: {k: err(block, k) for k in methods} for day, block in days.items()}

    def avg(dates):
        return {k: rounded(mean(values[d][k] for d in dates)) for k in methods}

    results = {
        "days": len(days),
        "hours": sum(map(len, days.values())),
        "mean_daily_error_pct": avg(days),
        "by_quarter": {
            str(q): avg([d for d in days if (d.month - 1) // 3 + 1 == q])
            for q in range(1, 5)
        },
    }
    dates = sorted(days)
    for key in ("week", "eia_forecast"):
        diffs = [values[d]["prior"] - values[d][key] for d in dates]
        model = calendar_interval(dates, diffs, 7, rho=RHO)
        results["prior_minus_" + key + "_pp"] = {
            "daily": rounded(mean(diffs)),
            "weekly": rounded(model.center),
            "valid_windows": int(model.valid_windows),
            "weekly_working_95": [rounded(model.low), rounded(model.high)],
        }
    return results


def england(data):
    counts = Counter()
    groups = defaultdict(list)
    loads = {}
    for row in data:
        t = utc(row["begin"])
        day = t.astimezone(EAST).date()
        numbers = {
            k: Decimal(row[k]) if row[k] else None
            for k in ("load", "prior", "other", "eia_forecast", "eia_load")
        }
        put(loads, t, numbers["load"])
        if day.year != 2025:
            continue
        numbers["week"] = loads[t - 7 * DAY]
        if not all(
            numbers[k] is not None and numbers[k] > 0
            for k in ("load", "other", "eia_forecast", "week")
        ):
            raise ValueError(t)
        prior = utc(row["created"]) if row["created"] else None
        other = utc(row["other_created"])
        counts["hours"] += 1
        counts["other_matches_eia"] += numbers["other"] == numbers["eia_forecast"]
        counts["other_created_at_or_after_start"] += other >= t
        counts["other_created_next_day"] += other.astimezone(EAST).date() > day
        if (
            admissible(prior, t)
            and numbers["prior"] is not None
            and numbers["prior"] > 0
        ):
            counts["prior_available"] += 1
            different = numbers["prior"] != numbers["eia_forecast"]
            counts["prior_differs_from_eia"] += different
            counts["prior_differs_and_other_created_at_or_after_start"] += (
                different and other >= t
            )
        else:
            numbers["prior"] = None
        if numbers["eia_load"] is not None and numbers["eia_load"] > 0:
            counts["federal_load_available"] += 1
            counts["load_matches_rounded"] += (
                round(numbers["load"]) == numbers["eia_load"]
            )
        groups[day].append(numbers)
    valid = year_blocks(groups)
    paired = {
        d: r
        for d, r in valid.items()
        if all(v["eia_load"] is not None and v["eia_load"] > 0 for v in r)
    }
    return {
        "alignment": dict(counts),
        "excluded_dates": [str(d) for d in groups if d not in valid],
        "all": compare(valid),
        "matched_eia_load_days": len(paired),
        "paired_outcomes": {
            target: {
                k: rounded(mean(err(block, k, target) for block in paired.values()))
                for k in ("prior", "eia_forecast", "week")
            }
            for target in ("load", "eia_load")
        },
    }


def report():
    lock = (HERE / "sources.json").read_bytes()
    locks = json.loads(lock)
    if (
        digest((HERE.parent / "transfer/sources.json").read_bytes())
        != locks["federal_manifest_sha256"]
    ):
        raise ValueError("EIA manifest changed")
    return {
        "sources_sha256": digest(lock),
        "working_rho": RHO,
        "texas": texas(rows("texas", locks), locks),
        "new_england": england(rows("new_england", locks)),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    data = json.dumps(report(), sort_keys=True, indent=2) + "\n"
    path = HERE / "results.json"
    if cli.parse_args().check:
        if path.read_text() != data:
            raise SystemExit("Operator replay differs")
    else:
        path.write_text(data)
    print("ISO New England and ERCOT replayed")
