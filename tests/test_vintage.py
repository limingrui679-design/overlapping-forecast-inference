import unittest
from datetime import date

from vintage.replay import START, STEP, load, predict, run, score


class ArchiveTest(unittest.TestCase):
    def test_future_files_do_not_change_bounds(self):
        panel = load()
        for i in range(5):
            t = START + i * STEP
            past = {a: panel[a] for a in panel if a < t}
            self.assertEqual(predict(panel, "PJM", t), predict(past, "PJM", t))
            self.assertEqual(predict(panel, "PJM", t)[1], max(i - 1, 0))

    def test_matched_dates(self):
        rows = run()["rows"]
        self.assertEqual(len({(r["region"], r["start"]) for r in rows}), 68)
        for r in rows:
            self.assertLess(r["available"], r["start"])
            self.assertGreaterEqual(
                date.fromisoformat(r["early_date"]),
                date.fromisoformat(r["start"]) + STEP,
            )
            self.assertGreaterEqual(r["days"], 24)
            if not r["updates"]:
                self.assertEqual(r["fixed"], r["rolling"])

    def test_interval_penalty(self):
        self.assertEqual(score((-1, 2), 2), (3, True))
        self.assertEqual(score((-1, 2), -3), (23, False))
