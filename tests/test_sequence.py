import json
import unittest
from datetime import date

from vintage.fetch import sources
from vintage.sequence import (
    DAY,
    HERE,
    ORIGINS,
    START,
    STEP,
    TRAIN,
    blocks,
    bounds,
    evaluate,
    read,
    worst_group,
)


class ClockTest(unittest.TestCase):
    def test_exclusion_search_preserves_pair_weights(self):
        held = [
            {"region": k, "late": 0, "fixed": [0, 1 + width], "live": [0, 1]}
            for k, width in [("a", 1), ("a", 1), ("b", 4), ("c", -1)]
        ]
        self.assertEqual(
            worst_group(held, "abc", 1),
            {"removed": ["b"], "gain": 0.333333, "tested": 3, "nonpositive": 0},
        )
        self.assertEqual(worst_group(held, "abc", 2)["nonpositive"], 1)

    def test_schedule(self):
        schedule = json.loads((HERE / "releases.json").read_text())
        self.assertEqual(len(sources(schedule)), 38)
        dates = sorted(map(date.fromisoformat, schedule["schedule"]))
        self.assertEqual(len(dates), 104)
        data, stamps = read()
        for t in ORIGINS:
            self.assertEqual(
                stamps[t], next(a for a in dates if a >= t + STEP + 7 * DAY)
            )
        for r in schedule["releases"]:
            a = date.fromisoformat(r["created"][:10])
            if r["kind"] == "seed":
                self.assertEqual(a, max(d for d in dates if d < START))
            for f in r["files"]:
                self.assertIn("/" + str(schedule["schedule"][str(a)]) + "/", f["url"])
        self.assertEqual(len(data), 14)

    def test_not_even_a_same_day_archive(self):
        seed = list(range(24))
        obs = {START + i * DAY: -10 for i in range(28)}
        t = START + 3 * STEP
        self.assertEqual(bounds(seed, obs, {START: t}, t), ((1, 22), []))
        self.assertEqual(bounds(seed, obs, {START: t - DAY}, t), ((1, 22), [START]))
        self.assertEqual(bounds(seed, obs, {START: t + DAY}, t)[1], [])

    def test_small_seed_does_not_grow(self):
        seed = list(range(23))
        t = START + 2 * STEP
        values = {START + i * DAY: 75 for i in range(24)}
        self.assertEqual(bounds(seed, values, {START: t - DAY}, t)[0], (2, 22))
        values.pop(START)
        self.assertEqual(bounds(seed, values, {START: t - DAY}, t)[0], (1, 21))

    def test_future_deletion(self):
        p, stamps = read()
        for r, d in p.items():
            base = blocks(d["seed"], TRAIN)[-24:]
            for t in ORIGINS:
                visible = {
                    k: v
                    for k, v in d["initial"].items()
                    if stamps[START + ((k - START) // STEP) * STEP] < t
                }
                self.assertEqual(
                    bounds(base, d["initial"], stamps, t),
                    bounds(base, visible, stamps, t),
                    r,
                )

    def test_revisions_do_not_steer_live_choices(self):
        p, stamps = read()
        first = evaluate(p, stamps)
        for d in p.values():
            d["late"].clear()
        second = evaluate(p, stamps)
        self.assertEqual(len(first), 350)
        for a, b in zip(first, second, strict=True):
            for k in ("fixed", "live", "last_release", "updates"):
                self.assertEqual(a[k], b[k])
            self.assertIsNone(b["late"])
            if a["last_release"]:
                self.assertLess(a["last_release"], a["origin"])
            self.assertEqual(a["days"] < 24, a["late"] is None)
