"""Guard against look-ahead, DST collisions and silently bridged gaps in New York."""

import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from nyiso.build import ingest_operator, put, sources, verify
from nyiso.replay import DAY, flags, losses, read, report


class OperatorAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read()
        cls.years = report(cls.data)["years"]

    def test_pins_and_duplicates(self):
        pins = sources()
        self.assertEqual(len({p["name"] for p in pins}), 54)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / pins[0]["name"]
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(path, pins[0]["sha256"])
        with self.assertRaises(ValueError):
            put({"one": 1}, "one", 2)

    def test_reject_incomplete_and_duplicate_zone_rows(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "raw.zip"
            header = "Time Stamp,Time Zone,Name,PTID,Integrated Load\n"
            row = "03/09/2025 00:00:00,EST,CAPITL,61757,1273.4344\n"
            for n in (1, 2):
                with ZipFile(path, "w") as z:
                    z.writestr("20250309palIntegrated.csv", header + n * row)
                with self.assertRaises(ValueError):
                    ingest_operator(path, {}, {})

    def test_public_example_and_replay_boundaries(self):
        row = self.data[date(2025, 4, 2)][0]
        self.assertEqual(str(row["file_clock"]), "2025-04-01 07:40:18-04:00")
        self.assertEqual(str(row["load_clock"]), "2025-04-03 00:30:02-04:00")
        self.assertEqual(
            str(self.data[date(2024, 1, 1)][0]["utc"]), "2024-01-01 05:00:00+00:00"
        )
        self.assertEqual(
            str(self.data[date(2025, 12, 31)][-1]["utc"]), "2026-01-01 04:00:00+00:00"
        )

    def test_dst_and_exact_168_hour_lag(self):
        self.assertEqual(len(self.data), 731)
        for y, spring, autumn in ((2024, 10, 3), (2025, 9, 2)):
            self.assertEqual(len(self.data[date(y, 3, spring)]), 23)
            fall = date(y, 11, autumn)
            day = self.data[fall]
            self.assertEqual(len(day), 25)
            self.assertNotEqual(day[1]["utc"], day[2]["utc"])
            self.assertEqual(day[2]["week"], self.data[fall - 7 * DAY][2]["load"])
            self.assertEqual(day[-1]["week"], self.data[fall - 6 * DAY][0]["load"])

    def test_gate_uses_file_clocks_only(self):
        for day, reason in (
            (date(2025, 2, 6), "current"),
            (date(2025, 2, 7), "prior"),
            (date(2025, 1, 17), "week"),
        ):
            self.assertEqual(flags(day, self.data[day]), [reason])
        # Withhold the target value and both EIA fields. Equality is too late.
        d = date(2025, 3, 14)
        row = {
            k: self.data[d][0][k] for k in ("file_clock", "prior_clock", "week_clock")
        }
        self.assertEqual(flags(d, [row]), [])
        self.assertEqual(flags(d, [dict(row, week_clock=row["file_clock"])]), ["week"])
        self.assertEqual(
            flags(d, [dict(row, prior_clock=row["file_clock"])]), ["prior"]
        )

    def test_zeros_are_separate_from_late_files(self):
        for year in self.years.values():
            self.assertEqual(year["eia_forecast_exact"] + 46, year["operator_hours"])
            self.assertEqual(year["eia_forecast_nonpositive"], 46)
            self.assertTrue(
                set(year["clock_exclusions"]).isdisjoint(year["eia_incomplete_days"])
            )
        self.assertEqual(self.years["2025"]["matched"]["days"], 357)

    def test_weighted_error_and_gap_preservation(self):
        rows = [{"forecast": 10, "load": 20}, {"forecast": 40, "load": 30}]
        self.assertEqual(losses(rows, ("forecast",)), {"forecast": 40.0})
        for y, n, windows in (("2024", 359, 334), ("2025", 360, 336)):
            a = self.years[y]["strict"]
            self.assertEqual((a["days"], a["seven_day_windows"]), (n, windows))
            self.assertEqual(
                a["vs_prior"]["artificial_windows_if_compressed"], n - 6 - windows
            )
            self.assertLess(a["vs_prior"]["weekly_working_interval_pp"][1], 0)
            strict = self.years[y]["extra_sixteen_hours"]
            self.assertGreater(strict["vs_prior"]["weekly_working_interval_pp"][1], 0)
            self.assertLess(strict["vs_week"]["weekly_working_interval_pp"][1], 0)
