"""Operator release timestamps, calendar holes and paired forecast comparisons."""

import json
import unittest
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from operator_clocks.build import HERE, texas_docs, utc
from operator_clocks.replay import admissible, check_texas, err, report, rows, texas


class ClockAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((HERE / "sources.json").read_text())
        cls.data = report()
        cls.docs = {
            (int(d["ReportTypeID"]), utc(d["PublishDate"])) for d in texas_docs()
        }

    def test_absolute_time_and_target_day(self):
        t = utc("2025-11-02T01:00:00-05:00")
        self.assertEqual(t - utc("2025-11-02T01:00:00-04:00"), timedelta(hours=1))
        self.assertTrue(admissible(utc("2025-11-01T09:00:00-04:00"), t))
        self.assertFalse(admissible(utc("2025-11-02T01:00:00-04:00"), t))
        self.assertFalse(admissible(None, t))
        with self.assertRaises(ValueError):
            utc("2025-11-01T09:00:00")

    def test_clock_fields_and_coverage(self):
        e = self.data["new_england"]
        self.assertEqual(len(self.lock["new_england_projection_sha256"]), 186)
        self.assertEqual(e["excluded_dates"], ["2025-11-02"])
        self.assertEqual(e["all"]["hours"], 8760 - 25)
        self.assertEqual(e["all"]["prior_minus_week_pp"]["valid_windows"], 352)
        self.assertEqual(e["matched_eia_load_days"], 362)
        self.assertEqual(e["alignment"]["prior_differs_from_eia"], 5650)
        self.assertEqual(e["alignment"]["other_matches_eia"], 8760)
        self.assertEqual(
            e["alignment"]["prior_differs_and_other_created_at_or_after_start"], 3854
        )
        for scores in e["all"]["by_quarter"].values():
            self.assertLess(scores["eia_forecast"], scores["prior"])
            self.assertLess(scores["prior"], scores["week"])

    def test_utc_join_and_late_creation(self):
        # A numerical match in the alternative stream is not a clock for EIA.
        r = next(
            r
            for r in rows("new_england", self.lock)
            if utc(r["begin"]) == utc("2025-01-07T03:00:00-05:00")
        )
        self.assertEqual(int(r["prior"]), 13660)
        self.assertEqual(int(r["other"]), 13840)
        self.assertEqual(int(r["eia_forecast"]), 13840)
        self.assertEqual(round(Decimal(r["load"])), int(r["eia_load"]))
        self.assertLess(utc(r["created"]), utc(r["begin"]))
        self.assertGreater(utc(r["other_created"]), utc(r["begin"]))

    def test_unpublished_or_wrong_day(self):
        r = next(rows("texas", self.lock))
        check_texas(r, self.docs)
        with self.assertRaises(ValueError):
            check_texas(r, set())
        with self.assertRaises(ValueError):
            check_texas(dict(r, week_published=r["load_published"]), self.docs)

    def test_no_pseudoreplication(self):
        all_rows = list(rows("texas", self.lock))
        counts = Counter(r["begin"] for r in all_rows)
        self.assertEqual(len(counts), 120)
        self.assertEqual(set(counts.values()), {24})
        with self.assertRaises(ValueError):
            texas(all_rows[1:], self.lock)
        with self.assertRaises(ValueError):
            texas([*all_rows, all_rows[0]], self.lock)
        with self.assertRaises(ValueError):
            texas([dict(all_rows[0], load="10"), *all_rows[1:]], self.lock)

    def test_daily_denominator_and_endpoint_selection(self):
        self.assertEqual(
            err(
                [{"forecast": 10, "load": 20}, {"forecast": 80, "load": 60}], "forecast"
            ),
            37.5,
        )
        tx = self.data["texas"]
        self.assertEqual(len(tx["mean_daily_error_pct"]), 25)
        self.assertEqual(tx["last_beats_first_days"], 3)
        self.assertEqual(tx["mean_daily_error_pct"]["23:30"], 0.822890)
