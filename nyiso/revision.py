"""Transfer a British threshold and New York revision rules to eleven later months."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from datetime import date
from itertools import combinations
from math import fsum, sqrt
from statistics import NormalDist, mean

from gb_clock.build import LABEL, LICENCE
from gb_clock.decision import CUTS, decide, select, snapshot
from nyiso import extend
from nyiso.replay import DAY, HERE, flags, midnight, read

FREEZE = midnight(date(2025, 12, 29))
COST = 0.10
LAGS = (7, 14, 28)
POLICIES = ("british_gate", "local_gate", "fitted", "half", "full", "hold")
PAIRS = tuple(combinations(POLICIES, 2))
FAMILY = len(PAIRS) * len(LAGS)
Z = NormalDist().inv_cdf(1 - 0.05 / (2 * FAMILY))


def profile(rows):
    return tuple(
        tuple(float(r[k]) for r in rows) for k in ("prior", "forecast", "load")
    )


def train(old):
    return {
        d: profile(rows)
        for d, rows in old.items()
        if d.year == 2025
        and not flags(d, rows)
        and max(r["load_clock"] for r in rows) < FREEZE
    }


def eligible(new, clearance=0):
    return {d: profile(r) for d, r in new.items() if not flags(d, r, clearance)}


def windows(days):
    starts = sorted(d for d in days if all(d + i * DAY in days for i in range(7)))
    if not starts:
        raise ValueError("No seven-day windows")
    return {d: tuple(d + i * DAY for i in range(7)) for d in starts}


def multiplicities(weeks):
    return Counter(d for block in weeks.values() for d in block)


def fit_fraction(data, weights, cost):
    """Each nonzero change creates one kink, plus the cost kink at zero."""
    if cost < 0:
        raise ValueError("Expected a nonnegative cost")
    knots = []
    for d, n in weights.items():
        a, b, y = data[d]
        unit = n / fsum(y)
        for early, late, actual in zip(a, b, y, strict=True):
            shift = late - early
            if shift:
                x = (actual - early) / shift
                knots.append((min(1.0, max(0.0, x)), abs(shift) * unit))
    if not knots or cost >= 1:
        return 0.0
    mass = fsum(w for _, w in knots)
    knots.append((0.0, mass * cost))
    # Pick the smallest minimizer when the objective is flat.
    target = mass * (1 + cost) / 2
    seen = 0.0
    for x, w in sorted(knots):
        seen += w
        if seen >= target:
            return x
    raise ArithmeticError("Missing weighted median")


def parts(data, policy):
    """Select the action using only the two forecasts, then reveal outcomes."""
    answer = {}
    for d, (a, b, y) in data.items():
        x = policy(a, b)
        if not 0 <= x <= 1:
            raise ValueError("Invalid fraction")
        error = fsum(abs(u + x * (v - u) - t) for u, v, t in zip(a, b, y, strict=True))
        moved = x * fsum(abs(v - u) for u, v in zip(a, b, strict=True))
        scale = 100 / fsum(y)
        answer[d] = (scale * error, scale * moved)
    return answer


def threshold(k):
    return lambda a, b: float(decide(a, b, k))


def weekly(days, weeks, cost):
    return {
        start: fsum(days[d][0] + cost * days[d][1] for d in block) / 7
        for start, block in weeks.items()
    }


def fit(data):
    blocks = windows(data)
    weights = multiplicities(blocks)
    frac = fit_fraction(data, weights, COST)
    losses = {
        k: mean(weekly(parts(data, threshold(k)), blocks, COST).values()) for k in CUTS
    }
    local = min(CUTS, key=lambda k: (losses[k], -k))
    # Refit the original British rule on its own published training partition.
    british = select(snapshot()[0], COST)
    return {
        "fraction": frac,
        "british_gate": british,
        "local_gate": local,
        "training_days": len(data),
        "last_training_day": str(max(data)),
        "training_windows": len(blocks),
        "training_gate_losses": {str(k): round(v, 7) for k, v in losses.items()},
    }


def compare(delta):
    mu = mean(delta.values())
    resid = {d: z - mu for d, z in delta.items()}
    estimates = {}
    for lag in LAGS:
        v = fsum(z * z for z in resid.values())
        for h in range(1, lag + 1):
            pairs = fsum(z * resid.get(d - h * DAY, 0) for d, z in resid.items())
            v += 2 * (1 - h / (lag + 1)) * pairs
        margin = Z * sqrt(max(v, 0)) / len(delta)
        estimates[str(lag)] = [round(mu - margin, 7), round(mu + margin, 7)]
    return {
        "difference_pp": round(mu, 7),
        "lower_loss_windows": sum(d < 0 for d in delta.values()),
        "bonferroni_bartlett_pp": estimates,
    }


def frontier(lines):
    """Intersect all pairwise loss inequalities on the nonnegative cost axis."""
    result = {}
    for name, (a, b) in lines.items():
        lo, hi = 0.0, float("inf")
        for c, d in lines.values():
            if b > d:
                hi = min(hi, (c - a) / (b - d))
            elif b < d:
                lo = max(lo, (c - a) / (b - d))
            elif a > c:
                hi = -1
        if hi >= lo:
            result[name] = [round(lo, 7), None if hi == float("inf") else round(hi, 7)]
    return result


def evaluate(data, rules, primary=True):
    weeks = windows(data)
    weights = multiplicities(weeks)
    policies = {
        "hold": lambda a, b: 0,
        "half": lambda a, b: 0.5,
        "full": lambda a, b: 1,
        "british_gate": threshold(rules["british_gate"]),
        "local_gate": threshold(rules["local_gate"]),
        "fitted": lambda a, b: rules["fraction"],
    }
    losses, details, lines = {}, {}, {}
    for key, policy in policies.items():
        rows = parts(data, policy)
        losses[key] = weekly(rows, weeks, COST)
        error, moved = [
            fsum(rows[d][j] * n for d, n in weights.items()) / weights.total()
            for j in (0, 1)
        ]
        lines[key] = (error, moved)
        details[key] = {
            "error_pct": round(error, 7),
            "movement_pct": round(moved, 7),
            "loss_pct": round(mean(losses[key].values()), 7),
            "changed_days_among_scored": sum(rows[d][1] > 0 for d in weights),
        }
    out = {
        "days": len(data),
        "days_in_windows": len(weights),
        "weeks": len(weeks),
        "false_windows_if_compressed": len(data) - 6 - len(weeks),
        "policies": details,
    }
    if primary:
        out["fixed_policy_cost_ranges"] = frontier(lines)
        out["paired_differences"] = {
            f"{a}_minus_{b}": compare({d: losses[a][d] - losses[b][d] for d in weeks})
            for a, b in PAIRS
        }
        out["delete_one_month_british_minus_full_pp"] = {
            str(m): round(
                mean(
                    losses["british_gate"][d] - losses["full"][d]
                    for d, block in weeks.items()
                    if all(t.month != m for t in block)
                ),
                7,
            )
            for m in sorted({d.month for d in data})
        }
    return out


def replay():
    old_bytes = gzip.decompress((HERE / "hours.csv.gz").read_bytes())
    old_pin = json.loads((HERE / "results.json").read_bytes())["ledger_sha256"]
    if hashlib.sha256(old_bytes).hexdigest() != old_pin:
        raise ValueError("Training data changed")
    old = read()
    rules = fit(train(old))
    extend.check(gzip.decompress(extend.LEDGER.read_bytes()))
    new = read(extend.LEDGER, (2026,), with_eia=False)
    if sorted(new) != [
        extend.BEGIN + i * DAY for i in range((extend.END - extend.BEGIN).days)
    ]:
        raise ValueError("Incomplete test calendar")
    first = min(r["prior_clock"] for rows in new.values() for r in rows)
    if first <= FREEZE:
        raise ValueError("Test forecast predates fit")
    return {
        "training_data_sha256": old_pin,
        "test_manifest_sha256": hashlib.sha256(
            extend.MANIFEST.read_bytes()
        ).hexdigest(),
        "british_data": LABEL,
        "licence": LICENCE,
        "freeze_utc": FREEZE.isoformat(),
        "first_test_prior": first.isoformat(),
        "cost": COST,
        "fit": rules,
        "operator_days": len(new),
        "operator_hours": sum(map(len, new.values())),
        "excluded": {str(d): flags(d, r) for d, r in new.items() if flags(d, r)},
        "family_size": FAMILY,
        "critical_value": round(Z, 7),
        "primary": evaluate(eligible(new), rules),
        "descriptive_16h": evaluate(eligible(new, 16), rules, primary=False),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    output = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    dest = HERE / "revision.json"
    if parser.parse_args().check:
        if output != dest.read_text():
            raise SystemExit("2026 revision comparison differs")
    else:
        dest.write_text(output)
    print("NYISO revision transfer complete")
