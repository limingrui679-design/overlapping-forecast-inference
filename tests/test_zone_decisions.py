"""Independent matrix calculation over all the matched ERCOT releases."""

import csv
import gzip
import json
import unittest
from fractions import Fraction
from itertools import combinations

import numpy as np

from operator_clocks import zone_decisions as zd
from operator_clocks import zone_source as src


class ZoneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads(zd.OUTPUT.read_bytes())
        cls.panels = src.read()

    def test_earlier_catalog_and_column_names(self):
        # 120 editions in the first release must agree with their original totals.
        with gzip.open(src.HERE / "texas.csv.gz", "rt") as f:
            prior = list(csv.DictReader(f))
        assert len(prior) == 2880
        assert src.ACTUAL[src.ZONES.index("SouthCentral")] == "SOUTH_C"
        assert src.ACTUAL[src.ZONES.index("Southern")] == "SOUTHERN"
        for row in prior:
            day = self.panels[row["begin"][:10]]
            hour = int(row["begin"][11:13]) + 1
            assert src.fixed(row["forecast"]) == sum(
                day[int(row["published"][11:13])][hour]
            )
            assert abs(src.fixed(row["load"]) - sum(day[24][hour])) <= 200
        old = json.loads((src.HERE / "sources.json").read_bytes())["texas_zip_sha256"]
        new = json.loads(src.LOCK.read_bytes())["archives"]
        assert sum(k in old for k in new) == 125
        assert all(old[k] == new[k] for k in set(old) & set(new))

    def test_exclusion_and_break_even(self):
        assert len(self.lock["days"]) == 6
        assert len(self.lock["clocks"]) == 276
        for day, row in self.lock["omit"].items():
            for name, pair in row["loss"].items():
                other = [
                    v["loss"][name] for d, v in self.lock["days"].items() if d != day
                ]
                np.testing.assert_allclose(
                    pair, np.mean(other, axis=0), rtol=0, atol=1.01e-8
                )
        cases = {"left": (0, 2), "right": (2, 0), "both": (1, 1)}
        intervals = zd.envelope(cases)
        assert len(intervals) == 2
        assert intervals[0]["end"] == "1/2"
        assert intervals[0]["at_end"] == ["both", "left", "right"]
        assert intervals[1]["leaders"] == ["right"]

    def test_all_clock_pairs_and_mixtures(self):
        # Alternative implementation: dates x editions x delivery hours x zones.
        cube = np.array(
            [
                [[panel[k][h] for h in range(1, 25)] for k in range(25)]
                for panel in self.panels.values()
            ],
            dtype=np.int64,
        )
        assert cube.shape == (6, 25, 24, 8)
        obs = cube[:, 24]
        scale = obs.sum((1, 2))
        cases = {tuple(v["hours"]): v for v in self.lock["clocks"]}
        assert set(cases) == set(combinations(range(24), 2))
        for (i, j), row in cases.items():
            a, b = cube[:, i], cube[:, j]
            change = b - a
            net = np.abs(change.sum(2)).sum(1) * 100 >= a.sum((1, 2))
            gross = np.abs(change).sum((1, 2)) * 100 >= a.sum((1, 2))
            zones = np.abs(change).sum(1) * 100 >= a.sum(1)
            assert not (net & ~gross).any()
            assert (net ^ gross).sum() == row["different"]
            plans = {
                "hold": a,
                "replace": b,
                "system": np.where(net[:, None, None], b, a),
                "gross": np.where(gross[:, None, None], b, a),
                "local": np.where(zones[:, None, :], b, a),
            }
            scores = {}
            for name, plan in plans.items():
                component = np.abs(plan - obs) + 0.1 * np.abs(plan - a)
                system = np.abs((plan - obs).sum(2)) + 0.1 * np.abs((plan - a).sum(2))
                losses = (
                    np.column_stack([system.sum(1), component.sum((1, 2))])
                    * 100
                    / scale[:, None]
                )
                scores[name] = losses.mean(0)
                np.testing.assert_allclose(
                    row["loss"][name], scores[name], atol=5.1e-9, rtol=0
                )
                if (i, j) == zd.MAIN:
                    saved = [d["loss"][name] for d in self.lock["days"].values()]
                    np.testing.assert_allclose(saved, losses, atol=5.1e-9, rtol=0)
            current = Fraction(0)
            for part in row["frontier"]:
                lo, hi = Fraction(part["start"]), Fraction(part["end"])
                assert lo == current < hi
                for label, frac in [
                    ("at_start", lo),
                    ("at_end", hi),
                    ("leaders", (lo + hi) / 2),
                ]:
                    prices = {
                        key: v[0] + float(frac) * (v[1] - v[0])
                        for key, v in scores.items()
                    }
                    expected = sorted(
                        k
                        for k, s in prices.items()
                        if abs(s - min(prices.values())) < 1e-11
                    )
                    assert expected == part[label]
                current = hi
            assert current == 1

    def test_exact_threshold_and_cancellation(self):
        a = {h: (100,) * 8 for h in range(1, 25)}
        b = {h: (101, 99) * 4 for h in range(1, 25)}
        choices = zd.decisions(a, b)
        assert not any(choices["system"])
        assert all(choices["gross"]) and all(choices["local"])
        assert not any(zd.decisions(a, a)["local"])
