"""Build the offline Pages panel directly from the verified result file."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT.parent / "showcase"
REPO = "https://github.com/limingrui679-design/overlapping-forecast-inference"
START = "<!-- operator clocks -->"
END = "<!-- /operator clocks -->"


def chart(region, title, scope, choices, methods):
    limit = max(v[k] for v in choices.values() for k in methods)
    options, views = [], []
    for i, (period, values) in enumerate(choices.items()):
        uid = f"clock-{region}-{i}"
        options.append(f'<option value="{uid}">{period}</option>')
        lines = []
        for key, label in methods.items():
            value = values[key]
            lines.append(
                f'<div class="clock-row"><span>{label}</span><span class="clock-rail" aria-hidden="true"><i style="width:{100 * value / limit:.5f}%"></i></span><b>{value:.2f}%</b></div>'
            )
        hidden = " hidden" if i else ""
        views.append(f'<div id="{uid}" data-issue{hidden}>' + "".join(lines) + "</div>")
    return f"""<div class="clock-sample">
<p class="kicker">{scope}</p>
<h3>{title}</h3>
<label for="clock-{region}">Period <select id="clock-{region}">{"".join(options)}</select></label>
<div aria-live="polite" aria-atomic="true">{"".join(views)}</div>"""


def render(result):
    ne = result["new_england"]
    base = ne["all"]
    counts = ne["alignment"]
    gap = base["prior_minus_eia_forecast_pp"]
    left = chart(
        "ne",
        "New England",
        "Creation time · 2025",
        {
            "Full year": base["mean_daily_error_pct"],
            **{f"Quarter {k}": v for k, v in base["by_quarter"].items()},
        },
        {"prior": "Prior day", "eia_forecast": "EIA archive", "week": "Prior week"},
    )
    tx = result["texas"]
    right = chart(
        "tx",
        "Texas",
        "Publication time · Dec 2026",
        {
            "All five days": tx["mean_daily_error_pct"],
            **{f"Dec {k[-2:]}": v for k, v in tx["daily_error_pct"].items()},
        },
        {"00:30": "00:30 CT", "23:30": "23:30 CT", "week": "Prior week"},
    )
    return f"""{START}
<section class="card clock-audit" id="operator-clocks" aria-labelledby="timing-title">
<p class="kicker">Operator timestamps</p>
<h2 id="timing-title">How does timing change the forecast comparison?</h2>
<p class="hint">Mean daily absolute error as a share of load. Lower is better. Compare bars within each grid.</p>
<div class="clock-grid">
{left}
<p>Across {base["days"]} complete days, forecasts created the day before had {gap["daily"]:.2f} percentage points more error than the EIA archive. The gap persisted in every quarter.</p>
</div>
{right}
<p>For deliveries on December 13–17, the final release beat the first on {tx["last_beats_first_days"]} of {len(tx["daily_error_pct"])} days. All {tx["issues"]} releases cover just {tx["distinct_targets"]} distinct hours.</p>
</div>
</div>
<details><summary>What do these timestamps establish?</summary>
<p>New England records creation times. Of {counts["prior_available"]:,} prior-day values, {counts["prior_differs_from_eia"]:,} differ from EIA. A separate operator series matches EIA throughout, but {counts["other_created_at_or_after_start"]:,} of its timestamps fall at or after delivery starts. Matching values cannot tell us when EIA received them.</p>
<p>Over {gap["valid_windows"]} complete seven-day windows the mean difference was +{gap["weekly"]:.2f} points, with a 95% working interval of +{gap["weekly_working_95"][0]:.2f} to +{gap["weekly_working_95"][1]:.2f}. The calculation retains calendar gaps and uses the 2020–22 correlation estimate.</p>
<p>Texas records publication times. We compare the earliest and latest of 24 releases on the previous day. The results file includes every release. Five dates are too few to judge seasonal performance.</p>
</details>
<nav class="links" aria-label="Operator timing evidence">
<a href="clock-results.json" download>All results ↓</a>
<a href="https://www.iso-ne.com/isoexpress/charts">ISO New England ↗</a>
<a href="https://www.ercot.com/mp/data-products/data-product-details?id=NP3-561-CD">ERCOT ↗</a>
<a href="{REPO}/tree/main/operator_clocks">Data &amp; methods ↗</a>
<a href="{REPO}/blob/main/operator_clocks/replay.py">Replay code ↗</a>
</nav>
</section>
{END}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    src = (ROOT / "results.json").read_bytes()
    target = SITE / "transfer.html"
    page = target.read_text()
    if page.count(START) != 1 or page.count(END) != 1:
        raise ValueError("Missing or duplicate operator panel")
    expected = page.split(START)[0] + render(json.loads(src)) + page.split(END)[1]
    download = SITE / "clock-results.json"
    if args.check:
        if page != expected or download.read_bytes() != src:
            raise SystemExit("Run python -m operator_clocks.panel")
    else:
        target.write_text(expected)
        download.write_bytes(src)


if __name__ == "__main__":
    main()
