"""Render the GB panel from the locked replay; no data requests at page load."""

import argparse
import json

from gb_clock.build import HERE
from operator_clocks.panel import REPO, SITE, chart

START = "<!-- gb clock -->"
END = "<!-- /gb clock -->"


def render(r):
    annual = r["annual"]
    metrics = {"Full year": annual["mean_daily_error_pct"]}
    metrics.update(
        {f"Quarter {k}": v["mean_daily_error_pct"] for k, v in r["quarters"].items()}
    )
    left = chart(
        "gb",
        "Great Britain",
        "Publication cutoffs · 2025",
        metrics,
        {"16": "16:00", "19": "19:00", "22": "22:00", "week": "Prior week"},
    )
    won = annual["last_better_days"]
    tied = annual["equal_days"]
    lost = annual["days"] - won - tied
    weeks = r["last_minus_first_weekly"]
    lo, hi = weeks["working_95_pp"]["14"]
    q4 = metrics["Quarter 4"]
    return f"""{START}
<section class="card clock-audit" id="gb-clock" aria-labelledby="gb-title">
<p class="kicker">Elexon · {annual["periods"]:,} settlement periods · {annual["days"]} delivery days</p>
<h2 id="gb-title">Is it worth waiting for a later forecast?</h2>
<p class="hint">Use the latest complete forecast published by each cutoff on the previous day, London time. Lower daily error is better.</p>
<div class="clock-grid">
{left}
<p>Each percentage measures absolute error as a share of daily demand, averaged over days.</p>
</div>
<div class="gb-note">
<p class="kicker">22:00 compared with 16:00 · Full year</p>
<h3>{won} wins, {lost} losses, {tied} ties</h3>
<p class="hint">The later forecast reduced average error in every quarter. On {r["unchanged_profiles"]} days, both forecasts were identical across all half-hours.</p>
<p><strong>Waiting until 22:00 did not always pay.</strong> In the fourth quarter, error was {q4["19"]:.2f}% at 19:00 and {q4["22"]:.2f}% at 22:00.</p>
<p>Across {weeks["windows"]} overlapping weeks, the 22:00 forecast averaged {-weeks["difference_pp"]:.3f} percentage points less error than at 16:00. The 95% working interval for that reduction was {-hi:.3f} to {-lo:.3f} points.</p>
</div>
</div>
<details><summary>How are issue times and overlaps checked?</summary>
<p>Each forecast covers a whole delivery day in one publication. We retained {r["complete_issues"]:,} complete editions and skipped {r["incomplete_issues"]} partial ones. The earlier week's observed demand had to be public before the first selected forecast. Clock changes produce 46 or 50 half-hours.</p>
<p>The weekly comparison allows correlated errors over 14 days. Using 7 or 28 days preserves the direction. This comparison measures forecast error. The cost of changing a plan is a separate decision.</p>
</details>
<nav class="links" aria-label="Great Britain forecast evidence">
<a href="gb-results.json" download>Quarterly results ↓</a>
<a href="{REPO}/blob/main/gb_clock/daily.json">Dated releases ↗</a>
<a href="https://www.elexon.co.uk/bsc/glossary/national-demand-forecast/">Elexon definition ↗</a>
<a href="{REPO}/tree/main/gb_clock">Methods &amp; sources ↗</a>
<a href="{REPO}/blob/main/gb_clock/replay.py">Replay code ↗</a>
<a href="{REPO}/blob/main/gb_clock/DECISION.md">Cost of changing a plan ↗</a>
</nav>
<small>{r["attribution"]} <a href="{r["licence"]}">Licence ↗</a></small>
</section>
{END}"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    data = (HERE / "results.json").read_bytes()
    page = SITE / "transfer.html"
    existing = page.read_text()
    if existing.count(START) != 1 or existing.count(END) != 1:
        raise ValueError("Missing or duplicate GB section")
    expected = (
        existing.split(START)[0] + render(json.loads(data)) + existing.split(END)[1]
    )
    download = SITE / "gb-results.json"
    if args.check:
        if expected != existing or download.read_bytes() != data:
            raise SystemExit("Run python -m gb_clock.panel")
    else:
        download.write_bytes(data)
        page.write_text(expected)


if __name__ == "__main__":
    main()
