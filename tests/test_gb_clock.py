"""Audit publication times, half-hour joins, missing records and calendar covariance."""

import json
import unittest
from datetime import date
from statistics import mean

from gb_clock.build import DAY, DAYS, HALF, HERE, clock, local, periods, put, windows
from gb_clock.replay import (
    HOURS,
    choose,
    evaluate,
    ledgers,
    score_day,
    weekly,
    working_band,
)


class GBPublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((HERE / "sources.json").read_text())
        cls.issues, cls.loads, cls.partial = ledgers(cls.lock)

    def test_both_clock_changes(self):
        self.assertEqual(periods(date(2025, 3, 30)), 46)
        self.assertEqual(periods(date(2025, 10, 26)), 50)
        self.assertEqual(local(date(2025, 6, 15), 16).hour, 15)
        self.assertEqual(local(date(2025, 1, 15), 16).hour, 16)
        self.assertEqual(sum(periods(d) for d in DAYS), 17520)
        with self.assertRaises(ValueError):
            clock("2025-01-01T12:00:00")

    def test_complete_only_and_no_hindsight(self):
        day = DAYS[0]
        cutoff = local(day - DAY, 16)
        self.assertEqual(
            choose(day, [cutoff - HALF, cutoff, cutoff + HALF], 16), cutoff
        )
        self.assertIsNone(choose(day, [cutoff - 7 * HALF, cutoff + HALF], 16))
        self.assertEqual(choose(day, [cutoff - 6 * HALF], 16), cutoff - 6 * HALF)
        original, _ = score_day(day, self.issues[day], self.loads)
        revised = {**self.issues[day], local(day) - HALF: (10000,) * 48}
        self.assertEqual(original, score_day(day, revised, self.loads)[0])
        altered = self.loads.copy()
        t = local(day)
        altered[t] = (t + HALF, 1)
        other, _ = score_day(day, self.issues[day], altered)
        self.assertEqual(original["published_utc"], other["published_utc"])
        self.assertNotEqual(original["load_sum"], other["load_sum"])

    def test_every_selected_clock_and_lag(self):
        self.assertEqual(len(self.lock["files"]), len(list(windows())))
        self.assertEqual(self.partial, 7)
        self.assertEqual(sum(map(len, self.issues.values())), 7299)
        self.assertEqual(set(self.issues), set(DAYS))
        for d in DAYS:
            selected = [choose(d, self.issues[d], h) for h in HOURS]
            self.assertEqual(sorted(set(selected)), selected)
            for h, t in zip(HOURS, selected, strict=True):
                self.assertLessEqual(t, local(d - DAY, h))
                self.assertEqual(len(self.issues[d][t]), periods(d))
            for p in range(periods(d)):
                begin = local(d) + p * HALF
                self.assertGreaterEqual(self.loads[begin][0], begin + HALF)
                self.assertLess(self.loads[begin - 7 * DAY][0], selected[0])

    def test_missing_lag_and_equal_publication_are_ineligible(self):
        d = DAYS[10]
        lag = local(d) - 7 * DAY
        loads = self.loads.copy()
        del loads[lag]
        self.assertIsNone(score_day(d, self.issues[d], loads)[0])
        loads[lag] = (choose(d, self.issues[d], 16), 23000)
        self.assertIsNone(score_day(d, self.issues[d], loads)[0])
        with self.assertRaises(ValueError):
            put({"a": 3}, "a", 4)

    def test_hac_matches_direct_covariance_with_calendar_hole(self):
        dates = DAYS[:7] + DAYS[8:16]
        y = {d: v for v, d in enumerate(dates)}
        self.assertEqual(weekly(y)["windows"], 3)
        mu = mean(y.values())
        variance = (
            sum(
                (v - mu) * (w - mu) * max(1 - abs((d - e).days) / 4, 0)
                for d, v in y.items()
                for e, w in y.items()
            )
            / len(y) ** 2
        )
        self.assertEqual(
            working_band(y, 3),
            [round(mu + s * 1.96 * variance**0.5, 6) for s in (-1, 1)],
        )

    def test_fixed_contrasts(self):
        report = evaluate()["results"]
        self.assertEqual(report["excluded_days"], {})
        self.assertEqual(report["annual"]["last_better_days"], 195)
        self.assertEqual(report["unchanged_profiles"], 43)
        self.assertEqual(report["fresh_30_minutes"]["days"], 364)
        self.assertEqual(report["last_minus_first_weekly"]["windows"], 359)
        self.assertLess(report["drop_one_month_daily_range_pp"][1], 0)
        for quarter in report["quarters"].values():
            errors = quarter["mean_daily_error_pct"]
            self.assertLess(errors["22"], errors["16"])
        q4 = report["quarters"]["4"]["mean_daily_error_pct"]
        self.assertLess(q4["19"], q4["22"])
