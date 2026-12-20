"""Compare decisions made with system and local information on exactly matched loads."""

import argparse
import json
from fractions import Fraction
from itertools import combinations, pairwise
from statistics import mean

from operator_clocks.zone_source import HERE, ZONES, read

OUTPUT = HERE / "zone_decisions.json"
PAGE = HERE.parent / "showcase" / "zone-data.js"
# The last hourly report strictly before each of the two British wall-clock cutoffs.
MAIN = (15, 21)
POLICIES = ("hold", "replace", "system", "gross", "local")
HOURS = range(1, 25)


def movement(a, b):
    return tuple(sum(abs(b[t][z] - a[t][z]) for t in HOURS) for z in range(8))


def net(a, b):
    return sum(abs(sum(b[t]) - sum(a[t])) for t in HOURS)


def decisions(a, b):
    """Choose the eight edit flags from the two forecasts only, before seeing the load."""
    initial = tuple(sum(a[t][z] for t in HOURS) for z in range(8))
    delta = movement(a, b)
    total = sum(initial)
    return {
        "hold": (False,) * 8,
        "replace": (True,) * 8,
        "system": (100 * net(a, b) >= total,) * 8,
        "gross": (100 * sum(delta) >= total,) * 8,
        "local": tuple(100 * d >= v for d, v in zip(delta, initial, strict=True)),
    }


def score(a, b, y):
    masks = decisions(a, b)
    denom = sum(sum(y[t]) for t in HOURS)
    # Work in exact percentage points. One unit of plan movement costs a tenth of a unit of error.
    costs = {}
    for name, mask in masks.items():
        plan = {
            t: tuple(b[t][z] if flag else a[t][z] for z, flag in enumerate(mask))
            for t in HOURS
        }

        def loss(distance, candidate=plan):
            return Fraction(
                10 * (10 * distance(candidate, y) + distance(candidate, a)), denom
            )

        costs[name] = (loss(net), loss(lambda x, w: sum(movement(x, w))))
    return costs


def average(rows):
    return {k: tuple(mean(r[k][j] for r in rows) for j in (0, 1)) for k in POLICIES}


def envelope(costs):
    """Exact lower envelope in the share of the objective charged locally."""
    bounds = {Fraction(0), Fraction(1)}
    for x, y in combinations(costs.values(), 2):
        slope = (x[1] - x[0]) - (y[1] - y[0])
        if slope:
            crossing = Fraction(y[0] - x[0], slope)
            if 0 < crossing < 1:
                bounds.add(crossing)

    def winners(t):
        values = {k: (1 - t) * x + t * y for k, (x, y) in costs.items()}
        best = min(values.values())
        return sorted(k for k in values if values[k] == best)

    result = []
    cuts = sorted(bounds)
    for start, end in pairwise(cuts):
        mid = winners((start + end) / 2)
        if result and result[-1]["leaders"] == mid and result[-1]["at_end"] == mid:
            result[-1].update(end=str(end), at_end=winners(end))
        else:
            result.append(
                {
                    "start": str(start),
                    "end": str(end),
                    "leaders": mid,
                    "at_start": winners(start),
                    "at_end": winners(end),
                }
            )
    return result


def rounded(x):
    return round(float(x), 8)


def snapshot(costs):
    return {
        "loss": {k: list(map(rounded, v)) for k, v in costs.items()},
        "frontier": envelope(costs),
    }


def evidence(panel, early, late):
    a, b = panel[early], panel[late]
    base = sum(sum(a[t]) for t in HOURS)
    delta = movement(a, b)
    return {
        "net": rounded(100 * net(a, b) / base),
        "gross": rounded(100 * sum(delta) / base),
        "zones": [
            z for z, use in zip(ZONES, decisions(a, b)["local"], strict=True) if use
        ],
        "hourly": [
            [round((b[t][z] - a[t][z]) / 10000, 4) for z in range(8)] for t in HOURS
        ],
    }


def compute(panels):
    clocks = []
    for early, late in combinations(range(24), 2):
        rows = {d: score(p[early], p[late], p[24]) for d, p in panels.items()}
        contrasts = 0
        for p in panels.values():
            choices = decisions(p[early], p[late])
            contrasts += choices["system"] != choices["gross"]
        clocks.append(
            {
                "hours": [early, late],
                "different": contrasts,
                **snapshot(average(list(rows.values()))),
            }
        )
        if (early, late) == MAIN:
            days = {
                d: {**evidence(p, early, late), **snapshot(rows[d])}
                for d, p in panels.items()
            }
            omit = {
                d: snapshot(average([r for day, r in rows.items() if day != d]))
                for d in panels
            }
    return {
        "early": MAIN[0],
        "late": MAIN[1],
        "zones": ZONES,
        "days": days,
        "omit": omit,
        "clocks": clocks,
    }


def render(data):
    return json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    report = compute(read())
    raw = render(report)
    page = "window.zoneStudy=" + raw.strip() + ";\n"
    if cli.parse_args().check:
        if raw != OUTPUT.read_text() or page != PAGE.read_text():
            raise SystemExit("Zone decisions changed")
    else:
        OUTPUT.write_text(raw)
        PAGE.write_text(page)
    print(
        "Dates, clock pairs, trigger disagreements:",
        len(report["days"]),
        len(report["clocks"]),
        sum(x["different"] for x in report["clocks"]),
    )
    print(next(x for x in report["clocks"] if tuple(x["hours"]) == MAIN))
