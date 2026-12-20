"""Re-score NYISO from the two UTC tables with separate calendar and HAC logic."""

import gzip
import hashlib
import json
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.stats import norm

from nyiso import extend, revision

ROOT = Path(__file__).resolve().parents[1]
EAST = "America/New_York"


def direct(file, year, lag=0):
    """Read original clocks as UTC and reconstruct date filters from scratch."""
    df = pd.read_csv(file)
    for key in ["utc", "file_clock", "prior_clock", "load_clock"]:
        df[key] = pd.to_datetime(df[key], utc=True)
    df["week_clock"] = df.load_clock.shift(168)
    df["day"] = df.utc.dt.tz_convert(EAST).dt.tz_localize(None).dt.normalize()
    df = df.loc[df.day.dt.year == year].copy()
    times = df.utc
    if not times.diff().dropna().eq(pd.Timedelta(hours=1)).all():
        raise ValueError("Non-consecutive UTC hours")
    df["eligible"] = True
    for col, n in [("file_clock", 1), ("prior_clock", 2)]:
        local = df[col].dt.tz_convert(EAST).dt.tz_localize(None).dt.normalize()
        df["eligible"] &= (df.day - local).dt.days == n
    lag = pd.Timedelta(hours=lag)
    df["eligible"] &= df.file_clock + lag < df.day.dt.tz_localize(EAST)
    df["eligible"] &= df.prior_clock + lag < df.file_clock
    df["eligible"] &= df.week_clock + lag < df.file_clock
    if year == 2025:
        df["eligible"] &= df.load_clock < pd.Timestamp("2025-12-29T05:00:00Z")
    keep = df.groupby("day").eligible.transform("all")
    return df.loc[keep].copy()


def score(df, action):
    """Sum hourly losses by local date, then roll along a full daily index."""
    updates = df.forecast - df.prior
    if isinstance(action, str):
        move = updates.abs().groupby(df.day).transform("sum")
        original = df.prior.groupby(df.day).transform("sum")
        take = (move * 10000 >= int(action) * original) & (move > 0)
        if action == "10001":
            take = take & False
        x = updates * take
    else:
        x = updates * action
    frame = (
        pd.DataFrame(
            {"error": (df.prior + x - df.load).abs(), "move": x.abs(), "load": df.load}
        )
        .groupby(df.day)
        .sum()
    )
    columns = 100 * frame[["error", "move"]].div(frame.load, axis=0)
    avg = columns.asfreq("D").rolling(7).mean().dropna()
    avg["loss"] = avg.error + 0.10 * avg.move
    return avg


class RevisionTransfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT / "nyiso/revision.json").read_text())
        cls.test = direct(extend.LEDGER, 2026)
        cls.primary = cls.report["primary"]

    def test_data_locks_and_calendar(self):
        files = extend.sources()
        self.assertEqual(len(files), 24)
        self.assertEqual(len({item["url"] for item in files}), 24)
        with self.assertRaises(ValueError):
            extend.check(gzip.decompress(extend.LEDGER.read_bytes())[:-1])
        sizes = self.test.groupby("day").size()
        self.assertEqual(sizes.shape[0], 327)
        self.assertEqual(sizes["2026-03-08"], 23)
        self.assertEqual(sizes["2026-11-01"], 25)
        omitted = pd.date_range("2026-01-01", "2026-11-30").difference(sizes.index)
        self.assertEqual(
            set(omitted.strftime("%Y-%m-%d")), set(self.report["excluded"])
        )
        self.assertGreater(
            self.test.prior_clock.min(), pd.Timestamp(self.report["freeze_utc"])
        )
        self.assertEqual(self.primary["false_windows_if_compressed"], 24)

    def test_no_future_outcomes_in_fit(self):
        data = revision.read()
        original = revision.train(data)
        for rows in data.values():
            for row in rows:
                if row["load_clock"] >= revision.FREEZE:
                    row["load"] *= 1000
        self.assertEqual(revision.train(data), original)
        self.assertEqual(len(original), 356)
        self.assertEqual(max(original), date(2025, 12, 27))

    def test_failed_http_fallback_keeps_the_same_hash_and_cache(self):
        entry = dict(extend.sources()[0], sha256=hashlib.sha256(b"locked").hexdigest())
        with (
            TemporaryDirectory() as tmp,
            patch.object(extend, "download", side_effect=OSError("short response")),
            patch.object(extend.shutil, "which", return_value="/usr/bin/curl"),
            patch.object(extend.subprocess, "run") as fallback,
        ):
            path = Path(tmp) / entry["name"]

            def receive(command, check):
                self.assertTrue(check)
                self.assertEqual(command[-1], entry["url"])
                Path(command[-2]).write_bytes(body)

            fallback.side_effect = receive
            body = b"truncated"
            with self.assertRaises(ValueError):
                extend.fetch_archive(path, entry)
            self.assertFalse(path.exists())
            body = b"locked"
            extend.fetch_archive(path, entry)
            self.assertEqual(path.read_bytes(), body)
            with self.assertRaises(OSError):
                extend.fetch_archive(path, entry)
            self.assertEqual(fallback.call_count, 2)
            self.assertEqual(path.read_bytes(), body)

    def test_training_with_separate_gate_and_boundary_derivative(self):
        train = direct(ROOT / "nyiso/hours.csv.gz", 2025)
        losses = {
            k: score(train, k).loss.mean()
            for k in ("0", "25", "50", "100", "200", "400", "10001")
        }
        fit = self.report["fit"]
        for k, value in losses.items():
            self.assertAlmostEqual(value, fit["training_gate_losses"][k], places=6)
        self.assertEqual(int(min(losses, key=losses.get)), fit["local_gate"])
        table = json.loads((ROOT / "gb_clock/decision.json").read_text())
        british = [
            s["cutoff_bps"]
            for s in table["scenarios"]
            if s["cost_per_change_unit"] == 0.1
        ]
        self.assertEqual(british, [fit["british_gate"]])
        # For a convex absolute loss, a negative left derivative proves the upper optimum.
        shift = train.forecast - train.prior
        slope = (np.sign(train.forecast - train.load) * shift).where(
            train.forecast != train.load, -shift.abs()
        ) + 0.1 * shift.abs()
        by_day = slope.groupby(train.day).sum() / train.load.groupby(train.day).sum()
        self.assertLess(by_day.asfreq("D").rolling(7).mean().mean(), 0)
        self.assertEqual(fit["fraction"], 1.0)

    def test_fraction_optimizer_against_all_breakpoints(self):
        rng = np.random.default_rng(123)
        for _ in range(60):
            a, b, y = rng.integers(1, 22, size=(3, 11)).astype(float)
            knots = {0.0, 1.0}
            for u, v, t in zip(a, b, y, strict=True):
                if u != v and 0 < (t - u) / (v - u) < 1:
                    knots.add((t - u) / (v - u))
            for c in (0, 0.10, 0.5, 1, 1.5):
                x = revision.fit_fraction({0: (a, b, y)}, {0: 1}, c)

                def loss(u, a=a, b=b, y=y, c=c):
                    return sum(abs(a + u * (b - a) - y) + c * u * abs(b - a))

                self.assertAlmostEqual(loss(x), min(map(loss, knots)))
        self.assertEqual(revision.fit_fraction({0: ([2], [2], [3])}, {0: 1}, 0), 0)
        self.assertEqual(
            revision.fit_fraction({0: ([1, 1], [2, 2], [1, 2])}, {0: 1}, 0), 0
        )

    def test_week_weights_and_gaps(self):
        days = [date(2025, 2, 1) + timedelta(days=i) for i in range(18) if i != 9]
        blocks = revision.windows(set(days))
        counts = revision.multiplicities(blocks)
        self.assertEqual(len(blocks), 5)
        self.assertEqual(Counter(counts.values()), {1: 4, 2: 8, 3: 5})
        with self.assertRaises(ValueError):
            revision.windows(days[:6])

    def test_all_policies_and_dense_covariance(self):
        keys = ["british_gate", "local_gate", "fitted", "half", "full", "hold"]
        actions = ["100", "25", 1.0, 0.5, 1.0, 0.0]
        panels = {}
        for panel, data in [
            (self.primary, self.test),
            (self.report["descriptive_16h"], direct(extend.LEDGER, 2026, 16)),
        ]:
            values = {}
            for name, action in zip(keys, actions, strict=True):
                cols = score(data, action)
                self.assertEqual(len(cols), panel["weeks"])
                row = panel["policies"][name]
                for k, field in zip(
                    ("move", "error", "loss"),
                    ("movement_pct", "error_pct", "loss_pct"),
                    strict=True,
                ):
                    self.assertAlmostEqual(cols[k].mean(), row[field], places=6)
                values[name] = cols.loss
            panels[panel["weeks"]] = pd.DataFrame(values)
        paired = self.primary["paired_differences"]
        self.assertEqual(len(paired), 15)
        self.assertEqual(self.report["family_size"], 45)
        scores = panels[297]
        days = (scores.index - scores.index[0]).days.to_numpy()
        gaps = abs(days[:, None] - days)
        for lag in (7, 14, 28):
            kernel = np.maximum(1 - gaps / (lag + 1), 0)
            for name, pair in paired.items():
                a, b = name.split("_minus_")
                delta = (scores[a] - scores[b]).to_numpy()
                e = delta - delta.mean()
                se = np.sqrt(e @ kernel @ e) / len(e)
                interval = delta.mean() + se * norm.ppf(1 - 0.025 / 45) * np.array(
                    [-1, 1]
                )
                np.testing.assert_allclose(
                    interval,
                    pair["bonferroni_bartlett_pp"][str(lag)],
                    atol=1e-7,
                    rtol=0,
                )
        for month, expected in self.primary[
            "delete_one_month_british_minus_full_pp"
        ].items():
            keep = np.stack(
                [
                    (scores.index - pd.Timedelta(i, "D")).month != int(month)
                    for i in range(7)
                ]
            ).all(0)
            self.assertAlmostEqual(
                (scores.british_gate - scores.full)[keep].mean(), expected, places=6
            )

    def test_fixed_policy_price_switches_and_ties(self):
        self.assertEqual(
            revision.frontier({"a": (1, 1), "b": (1, 1), "c": (2, 1)}),
            {"a": [0, None], "b": [0, None]},
        )
        ranges = self.primary["fixed_policy_cost_ranges"]
        for price in np.arange(0, 1.001, 0.001):
            fees = {
                name: s["error_pct"] + price * s["movement_pct"]
                for name, s in self.primary["policies"].items()
            }
            winners = [
                k
                for k, (low, high) in ranges.items()
                if low <= price and (high is None or price <= high)
            ]
            self.assertTrue(winners)
            for k in winners:
                self.assertAlmostEqual(fees[k], min(fees.values()), places=6)
