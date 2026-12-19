"""When should the evening desk revise a prior national demand plan?"""

import argparse
import json
from datetime import date
from statistics import mean

from gb_clock.build import DAY, HALF, HERE, LABEL, LICENCE, clock, local
from gb_clock.replay import choose, ledgers, periods, weekly

START = date(2025, 7, 1)
FREEZE = local(START - DAY)
# Minimum absolute volume changed, per 10,000 units of the 16:00 plan.
CUTS = (0, 25, 50, 100, 200, 400, 10001)
COSTS = (0, 0.1, 0.25, 0.5, 1)


def decide(early, late, cut):
    """Only two published schedules are visible. A zero revision takes no action."""
    if len(early) == 0 or len(early) != len(late) or min(early) <= 0:
        raise ValueError("Expected matching positive profiles")
    change = sum(abs(x - y) for x, y in zip(early, late, strict=True))
    return cut != CUTS[-1] and change > 0 and 10000 * change >= cut * sum(early)


def snapshot():
    choices, loads, _ = ledgers(json.loads((HERE / "sources.json").read_bytes()))
    selected = json.loads((HERE / "daily.json").read_bytes())["delivery_dates"]
    history = {}
    test = {}
    for s, row in selected.items():
        d = date.fromisoformat(s)
        issued = [choose(d, choices[d], h) for h in (16, 22)]
        if any(
            t != clock(row["published_utc"][str(hour)])
            for t, hour in zip(issued, (16, 22), strict=True)
        ):
            raise ValueError("Daily lock does not match the operator log")
        early, late = [choices[d][t] for t in issued]
        if d < START:
            if max(loads[local(d) + i * HALF][0] for i in range(periods(d))) >= FREEZE:
                continue
            partition = history
        else:
            if min(issued) < FREEZE:
                raise ValueError("Test forecasts appeared before rule selection")
            partition = test
        observed = [loads[local(d) + i * HALF][1] for i in range(periods(d))]
        denom = sum(observed)
        losses = [
            sum(abs(x - y) for x, y in zip(v, observed, strict=True))
            for v in (early, late)
        ]
        if denom != row["load_sum"] or losses != [
            row["absolute_error_sums"][k] for k in ("16", "22")
        ]:
            raise ValueError("Daily loss mismatch")
        size = sum(abs(a - b) for a, b in zip(early, late, strict=True))
        if abs(losses[0] - losses[1]) > size:
            raise ValueError("Triangle inequality failed")
        partition[d] = (
            100 * losses[0] / denom,
            100 * losses[1] / denom,
            100 * size / denom,
            {k: decide(early, late, k) for k in CUTS},
        )
    if len(test) != 184 or max(history) >= START - DAY:
        raise ValueError("Unexpected season split")
    return history, test


def losses(rows, k, cost):
    return {
        d: (b + cost * q if eligible[k] else a)
        for d, (a, b, q, eligible) in rows.items()
    }


def select(rows, cost):
    # Resolve equal training losses in favor of less frequent intervention.
    return min(CUTS, key=lambda k: (mean(losses(rows, k, cost).values()), -k))


def evaluate():
    history, test = snapshot()
    hold = losses(test, CUTS[-1], 0)
    update = losses(test, 0, 0)
    movement = mean(r[2] for r in test.values())
    output = []
    for cost in COSTS:
        cut = select(history, cost)
        fitted = losses(test, cut, cost)
        baseline = losses(test, 0, cost)
        output.append(
            {
                "cost_per_change_unit": cost,
                "cutoff_bps": None if cut == CUTS[-1] else cut,
                "changes": sum(r[-1][cut] for r in test.values()),
                "mean_cost_adjusted_loss": {
                    name: round(mean(v.values()), 6)
                    for name, v in (
                        ("hold", hold),
                        ("revise", baseline),
                        ("learned", fitted),
                    )
                },
                "learned_minus_hold": weekly({d: fitted[d] - hold[d] for d in test}),
                "learned_minus_revise": weekly(
                    {d: fitted[d] - baseline[d] for d in test}
                ),
            }
        )
    return {
        "attribution": LABEL,
        "licence": LICENCE,
        "training_days": len(history),
        "last_training_date": str(max(history)),
        "rule_frozen_utc": FREEZE.isoformat(),
        "test_days": len(test),
        "test_begin": str(START),
        "test_end": str(max(test)),
        "changed_days": sum(r[2] > 0 for r in test.values()),
        "average_movement_pct": round(movement, 6),
        "revise_break_even": round(
            (mean(hold.values()) - mean(update.values())) / movement, 6
        ),
        "scenarios": output,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = HERE / "decision.json"
    result = evaluate()
    if args.check:
        if result != json.loads(path.read_bytes()):
            raise SystemExit("Evening revision study changed")
    else:
        path.write_text(
            json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
    print(
        "Evening revision test",
        result["training_days"],
        result["test_days"],
        result["revise_break_even"],
    )
