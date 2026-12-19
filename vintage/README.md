# Would a later data release change the forecast comparison?

**[Longer test: 25 starts across 2025–26](SEQUENCE.md)** · 38 pinned files, 340 paired outcomes and 469 operator exclusion checks. The five-start comparison below uses its own calendar and update window.

The live decision is whether to update a local prediction interval when new reports arrive. The frozen baseline uses the same operator's history. This is a separate time test from the [geographic transfer study](../transfer/).

| History | Earlier coverage | Earlier score | Dec 14 coverage | Dec 14 score |
|---|---:|---:|---:|---:|
| Frozen | 54/68 | 15.388 | 54/68 | 15.332 |
| Rolling | 54/68 | 15.085 | 54/68 | 15.027 |

Seven paired outcomes changed; neither method saw a coverage flip. The rolling advantage is fragile. Dropping one **evaluation** period across all operators, retaining the history used at later origins, gives frozen minus rolling scores of +0.384, +0.377, +0.591, +0.246 and **−0.067** in date order. Keep monitoring both methods: five shared periods are not 68 independent time experiments.

## Information clock

* [Eight PUDL EIA-930 files](sources.json) span seven Zenodo archive dates (UTC, 2026). Only selected archives strictly before a start may inform that interval. These are archived reports, not original issuance logs or necessarily the earliest available releases.
* Compare hourly operator and week-lag absolute errors on the same 24 valid UTC hours. Divide their daily summed difference by total demand and multiply by 100. Average daily differences within each 28-day block. Negative values favour the operator. Require at least 24 complete days.
* Freeze up to 12 nonoverlapping blocks ending before July 1 from the July 6 archive. For rolling intervals replace the oldest blocks with closed evaluation blocks observable in the latest selected pre-start archive. Only 41 pairs can update. Use the existing [empirical order statistics](../validation/replay.py) at nominal 80%; the score is width plus ten times the distance outside the interval, lower is better.
* Starts: July 10, August 7, September 4, October 2 and October 30. Score against August 17, September 8, October 12, November 2 and December 1 reports respectively, then December 14, holding bounds and days fixed. Two of 70 operator-blocks miss the paired-day minimum. The later archive may still be revised.

## Reproduce from the repository root

`python vintage/replay.py --check` uses only the standard library and the bundled panel. [Per-block output](results.json) includes the actual history cutoff, interval bounds and both labels. `make verify` runs this check and the future-file exclusion tests.

For raw reconstruction install pandas, download each `url` in `sources.json` under its listed `file` name into a separate directory, then run `python vintage/prepare.py /path/to/downloads --check`. This verifies every SHA-256 before parsing and compares decompressed panel bytes.
