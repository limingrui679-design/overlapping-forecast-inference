"""Rebuild local history backwards from the test grid while keeping the release clock fixed."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import date
from itertools import pairwise
from statistics import mean, median

from transfer.replay import (
    DAY,
    END,
    HERE,
    METHODS,
    ROOT,
    START,
    WIDTH,
    blocks,
    macro,
    read,
)
from validation.replay import interval

FIRST = date(2023, 1, 1)
LAGS = (28, 0, 84)
ROLLING = METHODS.index("Rolling local")
OUTPUT = HERE / "alignment.json"


def require(valid, why):
    if not valid:
        raise ValueError(why)


def aligned_history(daily, first_test):
    """Walk back whole blocks, discarding only incomplete starts and low-support windows."""
    result = []
    t = first_test - WIDTH
    while t >= FIRST:
        values = [daily[t + DAY * k] for k in range(28) if t + DAY * k in daily]
        if len(values) >= 24:
            result.append((t, mean(values)))
        t -= WIDTH
    return result[::-1]


def available(history, cutoff):
    known = [(t, y) for t, y in history if t + WIDTH <= cutoff][-24:]
    require(10 <= len(known) <= 24, "Insufficient released history")
    return [y for _, y in known]


def limits(values, anchor):
    """Independently reconstruct the registered 80% interval variants."""
    local = interval(values, 0.2)
    weight = len(values) / (12 + len(values))
    blend = tuple(
        weight * b + (1 - weight) * a for a, b in zip(anchor, local, strict=True)
    )
    shift = median(values[-4:]) - median(values)
    translated = tuple(x + shift for x in local)
    envelope = (min(local[0], translated[0]), max(local[1], translated[1]))
    return local, blend, translated, envelope


def score(history, future, lag, anchor):
    """Use one cutoff for the frozen fit and a start-specific cutoff for each rolling fit."""
    require(
        len(future) >= 12
        and all(b[0] - a[0] >= WIDTH for a, b in pairwise(history + future)),
        "Unordered or overlapping calendar",
    )
    fixed = interval(available(history, START - lag * DAY), 0.2)
    output = [[] for _ in METHODS]
    for i, (start, truth) in enumerate(future):
        known = available(history + future[:i], start - lag * DAY)
        bands = (anchor, fixed, *limits(known, anchor))
        for row, (low, high) in zip(output, bands, strict=True):
            distance = max(low - truth, 0, truth - high)
            width = high - low
            row.append((int(distance == 0), width, width + 10 * distance))
    return output


def summarize(scores):
    return [[round(mean(x), 7) for x in zip(*rows, strict=True)] for rows in scores]


def transitions(old, new):
    # Count paired test outcomes, including offsetting changes within a cell.
    return [
        [
            sum(x[0] == before and y[0] != before for x, y in zip(a, b, strict=True))
            for before in (0, 1)
        ]
        for a, b in zip(old, new, strict=True)
    ]


def changes(pairs, method):
    before = [p["archive"][method] for p in pairs]
    after = [p["aligned"][method] for p in pairs]
    both = list(zip(before, after, strict=True))
    return {
        "any_metric": sum(a != b for a, b in both),
        "coverage": sum(a[0] != b[0] for a, b in both),
        "width": sum(a[1] != b[1] for a, b in both),
        "score_lower": sum(a[2] > b[2] for a, b in both),
        "score_higher": sum(a[2] < b[2] for a, b in both),
        "reach_80": sum(a[0] < 0.8 <= b[0] for a, b in both),
        "drop_below_80": sum(b[0] < 0.8 <= a[0] for a, b in both),
        "miss_to_hit": sum(p["switches"][method][0] for p in pairs),
        "hit_to_miss": sum(p["switches"][method][1] for p in pairs),
    }


def collect(pairs):
    return {
        "cells": len(pairs),
        "tests": sum(p["blocks"] for p in pairs),
        **{
            kind: macro([{"stats": p[kind]} for p in pairs])
            for kind in ("archive", "aligned")
        },
    }


def compare(daily, region, phase, anchor, reference):
    future = blocks(daily, START, END, phase)
    expected = START + phase * DAY
    historical = blocks(daily, FIRST, START, phase)
    continuous = aligned_history(daily, expected)
    require(
        future and future[0][0] == expected, "First test block failed the day count"
    )
    gap = (expected - historical[-1][0] - WIDTH).days
    require(gap == (3 if phase < 4 else 31), "Unexpected boundary separation")
    require(continuous[-1][0] + WIDTH == expected, "Incomplete final block")
    # A second construction from the training floor catches boundary and leap-day errors.
    require(
        continuous == blocks(daily, FIRST, expected, (expected - FIRST).days % 28),
        "Backwards and forward schedules disagree",
    )
    for lag in LAGS:
        original = score(historical, future, lag, anchor)
        aligned = score(continuous, future, lag, anchor)
        prior = reference[region, phase, lag]
        require(
            summarize(original) == prior["stats"] and len(future) == prior["blocks"],
            "Archived scores or test counts changed",
        )
        require(original[0] == aligned[0], "Source forecasts changed")
        yield {
            "region": region,
            "phase": phase,
            "lag": lag,
            "blocks": len(future),
            "gap_days": gap,
            "archive": prior["stats"],
            "aligned": summarize(aligned),
            "switches": transitions(original, aligned),
        }


def compute():
    archive = (HERE / "results.json").read_bytes()
    baseline = json.loads(archive)
    require(METHODS == baseline["methods"], "Method order changed")
    lookup = {(x["region"], x["phase"], x["lag"]): x for x in baseline["grid"]}
    old, current = read(ROOT / "data"), read(HERE)
    groups = {"Unseen": sorted(set(current) - set(old)), "Original": sorted(old)}
    require(
        groups["Unseen"] == baseline["new"]
        and groups["Original"] == baseline["reference"],
        "Different regions",
    )
    grid = []
    for phase in range(28):
        past = [
            v
            for d in old.values()
            for _, v in blocks(d, date(2020, 1, 1), FIRST, phase)
        ]
        anchor = interval(past, 0.2)
        for region, daily in sorted(current.items()):
            grid.extend(compare(daily, region, phase, anchor, lookup))
    require(len(grid) == len(lookup) == len(baseline["grid"]) == 1176, "Grid mismatch")
    gaps = Counter(p["gap_days"] for p in grid if p["lag"] == 0)
    summaries = {}
    for key, members in {**groups, **{r: [r] for r in sorted(current)}}.items():
        summaries[key] = {}
        for lag in LAGS:
            subset = [p for p in grid if p["region"] in members and p["lag"] == lag]
            panel = collect(subset)
            if key in groups:
                prior = next(
                    row
                    for row in baseline["rows"]
                    if row["name"] == key and row["lag"] == lag
                )
                require(panel["archive"] == prior["summary"], "Changed macro result")
                # Remove the same region on both sides before averaging the rest.
                omit = [
                    collect([p for p in subset if p["region"] != region])
                    for region in members
                ]
                differences = [
                    r["aligned"][ROLLING][2] - r["archive"][ROLLING][2] for r in omit
                ]
                panel["omit_region_score_delta"] = [
                    round(f(differences), 6) for f in (min, max)
                ]
            summaries[key][str(lag)] = panel
    switches = {}
    for key, entries in summaries.items():
        for lag, cell in entries.items():
            best = {}
            for kind in ("archive", "aligned"):
                scores = [row[2] for row in cell[kind]]
                require(scores.count(min(scores)) == 1, "Tied score minimum")
                best[kind] = METHODS[scores.index(min(scores))]
            cell["lowest_score"] = best
            if best["archive"] != best["aligned"]:
                switches.setdefault(key, []).append(int(lag))
    return {
        "score_winner_changes": switches,
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "groups": groups,
        "methods": METHODS,
        "metrics": ["coverage", "width", "interval_score"],
        "switch_order": ["miss_to_hit", "hit_to_miss"],
        "phase_grid": {
            "history_floor": str(FIRST),
            "start": str(START),
            "exclusive_end": str(END),
            "gap_counts": {str(k): v for k, v in sorted(gaps.items())},
            "aligned_contiguous": sum(gaps.values()),
            "tests_before_lags": sum(p["blocks"] for p in grid if p["lag"] == 0),
        },
        "changes": {k: changes(grid, i) for i, k in enumerate(METHODS)},
        "panels": summaries,
        "grid": grid,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = compute()
    # Compact the complete cell grid. The UI consumes the independently checked summaries.
    text = json.dumps(report, separators=(",", ":"), allow_nan=False) + "\n"
    public = ROOT / "showcase/alignment.json"
    for path in (OUTPUT, public):
        if args.check:
            require(
                path.read_text() == text,
                f"Rerun python -m transfer.alignment for {path.name}",
            )
        else:
            path.write_text(text)
    print("Verified 1,176 paired cells and the fixed test calendar.")


if __name__ == "__main__":
    main()
