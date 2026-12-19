"""Checks on the quarter-percent boundary, training and version accounting."""

import unittest

from gb_clock.decision import CUTS, decide, losses, select, snapshot


class TestRevision(unittest.TestCase):
    def test_plan_volume_denominator(self):
        self.assertTrue(decide([300, 100], [300, 101], 25))
        self.assertFalse(decide([300, 100], [300, 101], 50))
        self.assertFalse(decide([1], [1], 0))
        self.assertFalse(decide([1], [10], CUTS[-1]))
        with self.assertRaises(ValueError):
            decide([10], [10, 11], 0)

    def test_loss_tie_means_hold(self):
        rows = {1: (4, 2, 2, {x: x != CUTS[-1] for x in CUTS})}
        self.assertEqual(select(rows, 1), CUTS[-1])
        self.assertNotEqual(select(rows, 0), CUTS[-1])

    def test_release_time_and_triangle_bound(self):
        history, test = snapshot()
        self.assertGreater((min(test) - max(history)).days, 1)
        for r in (history, test):
            self.assertTrue(
                all(
                    x >= a - 1e-10
                    for x, (a, *_) in zip(
                        losses(r, 0, 1).values(), r.values(), strict=True
                    )
                )
            )
            self.assertEqual(losses(r, CUTS[-1], 0), losses(r, CUTS[-1], 1))
