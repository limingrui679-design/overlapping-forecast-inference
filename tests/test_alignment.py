"""Independent boundary, information-set and summary checks for the local block calendar."""

import hashlib
import json
import unittest
from collections import Counter
from datetime import date
from statistics import mean

from transfer import alignment as a
from transfer import replay as original

REPORT = json.loads(a.OUTPUT.read_text())
REFERENCE = json.loads((a.HERE / "results.json").read_text())
ROLLING = a.METHODS.index("Rolling local")


class CalendarAudit(unittest.TestCase):
    def test_all_phases_include_leap_day_and_close_exactly_at_first_test(self):
        daily = {a.FIRST + i * a.DAY: float(i) for i in range(760)}
        gaps = Counter()
        for phase in range(28):
            start = a.START + phase * a.DAY
            prior = original.blocks(daily, a.FIRST, a.START, phase)
            gaps[(start - prior[-1][0] - a.WIDTH).days] += 1
            history = a.aligned_history(daily, start)
            self.assertEqual(history[-1][0] + a.WIDTH, start)
            self.assertEqual((history[0][0] - a.FIRST).days, (3 + phase) % 28)
            self.assertTrue(
                any(t <= date(2024, 2, 29) < t + a.WIDTH for t, _ in history)
            )
            self.assertTrue(all(v == (t - a.FIRST).days + 13.5 for t, v in history))
        self.assertEqual(gaps, {3: 4, 31: 24})

    def test_support_and_exclusive_end(self):
        daily = {a.START - i * a.DAY: 1.0 for i in range(1, 25)}
        daily[a.START] = 1000
        self.assertEqual(a.aligned_history(daily, a.START), [(a.START - a.WIDTH, 1.0)])
        del daily[a.START - a.DAY]
        self.assertFalse(a.aligned_history(daily, a.START))

    def test_newest_unreleased_or_future_observations_cannot_change_a_band(self):
        start = a.START + 27 * a.DAY
        history = [(start - k * a.WIDTH, float(26 - k)) for k in range(26, 0, -1)]
        future = [(start + k * a.WIDTH, k * 0.5) for k in range(15)]
        for lag in a.LAGS:
            cutoff = start - lag * a.DAY
            released = a.available(history, cutoff)
            self.assertEqual(released[-1], 25 - lag // 28)
            self.assertLessEqual(len(released), 24)
            self.assertEqual(a.available(history, cutoff - a.DAY)[-1], released[-1] - 1)
            altered = [(t, y if t + a.WIDTH <= cutoff else 1e8) for t, y in history]
            changed = [future[0]] + [(t, -1e9) for t, _ in future[1:]]
            first = a.score(history, future, lag, (-4, 0))
            second = a.score(altered, changed, lag, (-4, 0))
            self.assertEqual([row[0] for row in first], [row[0] for row in second])
            # Frozen history remains as of January 1, even for phase 27.
            frozen = a.available(history, a.START - lag * a.DAY)
            self.assertEqual(frozen[-1], released[-1] - 1)
            known_width = original.interval(frozen, 0.2)
            self.assertTrue(
                all(r[1] == known_width[1] - known_width[0] for r in first[1])
            )

    def test_archived_scores_and_switch_conservation(self):
        digest = hashlib.sha256((a.HERE / "results.json").read_bytes()).hexdigest()
        self.assertEqual(digest, REPORT["archive_sha256"])
        old = {(s["region"], s["phase"], s["lag"]): s for s in REFERENCE["grid"]}
        observed = set()
        for cell in REPORT["grid"]:
            key = cell["region"], cell["phase"], cell["lag"]
            observed.add(key)
            self.assertEqual(cell["blocks"], old[key]["blocks"])
            self.assertEqual(cell["archive"], old[key]["stats"])
            self.assertEqual(cell["archive"][0], cell["aligned"][0])
            self.assertEqual(cell["switches"][0], [0, 0])
            for before, after, (gain, loss) in zip(
                cell["archive"], cell["aligned"], cell["switches"], strict=True
            ):
                self.assertEqual(
                    round(cell["blocks"] * (after[0] - before[0])), gain - loss
                )
                self.assertLessEqual(gain + loss, cell["blocks"])
        self.assertEqual(len(observed), 1176)
        self.assertEqual(observed, set(old))
        self.assertEqual(REPORT["phase_grid"]["tests_before_lags"], 7104)
        self.assertEqual(REPORT["phase_grid"]["gap_counts"], {"3": 56, "31": 336})

    def test_independent_replay_on_representative_boundary_phases(self):
        daily = original.read(a.HERE)["SWPP"]
        for phase in (0, 3, 4, 27):
            start = a.START + phase * a.DAY
            previous = original.blocks(daily, a.FIRST, start, (731 + phase) % 28)
            future = original.blocks(daily, a.START, a.END, phase)
            for delay in a.LAGS:
                cells = [
                    c
                    for c in REPORT["grid"]
                    if c["region"] == "SWPP"
                    and c["phase"] == phase
                    and c["lag"] == delay
                ]
                self.assertEqual(len(cells), 1)
                scores = []
                for i, (t, y) in enumerate(future):
                    lo, hi = original.bound(previous + future[:i], t, delay, (-1, 1))[0]
                    miss = max(lo - y, 0, y - hi)
                    scores.append((int(miss == 0), hi - lo, hi - lo + 10 * miss))
                metrics = [
                    round(mean(values), 7) for values in zip(*scores, strict=True)
                ]
                self.assertEqual(metrics, cells[0]["aligned"][ROLLING])

    def test_fewer_misses_and_better_scores_are_separate_events(self):
        r = REPORT["changes"]["Rolling local"]
        self.assertEqual(
            (r["any_metric"], r["coverage"], r["width"]), (1176, 407, 1176)
        )
        self.assertEqual((r["score_lower"], r["score_higher"]), (605, 571))
        self.assertEqual((r["reach_80"], r["drop_below_80"]), (51, 78))
        self.assertEqual((r["miss_to_hit"], r["hit_to_miss"]), (244, 330))
        self.assertEqual(sum(map(len, REPORT["score_winner_changes"].values())), 12)
        for name in REPORT["groups"]:
            self.assertNotIn(name, REPORT["score_winner_changes"])
        new = REPORT["panels"]["Unseen"]["28"]
        self.assertEqual(new["archive"][ROLLING], [0.773178, 11.049939, 17.36181])
        self.assertEqual(new["aligned"][ROLLING], [0.763438, 11.052362, 17.146239])
        self.assertLess(new["omit_region_score_delta"][1], 0)
