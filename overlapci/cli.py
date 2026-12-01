import argparse
import csv
import json
from dataclasses import asdict
from datetime import date, timedelta
from itertools import pairwise

from .intervals import compare


def main():
    p = argparse.ArgumentParser(
        description="Intervals for an equally spaced, ordered daily loss comparison."
    )
    p.add_argument("csv")
    p.add_argument("--column", default="loss")
    p.add_argument("--date", default="date")
    p.add_argument("--width", type=int, default=7)
    p.add_argument("--rho", type=float, default=0.0)
    p.add_argument("--seed", type=int, default=311)
    p.add_argument("--draws", type=int, default=999)
    a = p.parse_args()
    with open(a.csv, newline="") as f:
        rows = list(csv.DictReader(f))
    days = [date.fromisoformat(row[a.date]) for row in rows]
    if any(y - x != timedelta(days=1) for x, y in pairwise(days)):
        p.error("dates must increase by one calendar day without gaps")
    result = compare(
        [float(r[a.column]) for r in rows],
        a.width,
        rho=a.rho,
        seed=a.seed,
        repetitions=a.draws,
    )
    print(json.dumps({k: asdict(v) for k, v in result.items()}, indent=2))


if __name__ == "__main__":
    main()
