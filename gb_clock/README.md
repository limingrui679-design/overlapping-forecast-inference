# How much does waiting improve a national demand forecast?

For Great Britain in 2025, the latest complete forecast available by **22:00** reduced mean daily error by **0.122 percentage points** compared with the one available by **16:00**. It improved 195 days, worsened 127 and left the full forecast unchanged on 43. The 19:00 cutoff did best in the last quarter.

[Explore the quarters](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html#gb-clock) · [Cost of changing an existing plan](DECISION.md) · [Results](results.json) · [Daily publication times and losses](daily.json)

| 2025 deliveries | Days | Half-hours | By 16:00 | By 19:00 | By 22:00 | Prior week |
|---|---:|---:|---:|---:|---:|---:|
| Jan–Mar | 90 | 4,318 | 2.45% | 2.31% | 2.22% | 10.29% |
| Apr–Jun | 91 | 4,368 | 2.78% | 2.77% | 2.73% | 7.66% |
| Jul–Sep | 92 | 4,416 | 2.65% | 2.60% | 2.55% | 7.73% |
| Oct–Dec | 92 | 4,418 | 2.25% | 2.13% | 2.15% | 7.68% |
| Full year | 365 | 17,520 | 2.53% | 2.45% | 2.41% | 8.33% |

All times are London time on the day before delivery. The table averages daily ratios of total absolute error to total observed demand. Each half-hour represents average MW over an equal duration. Multiplying the numerator and denominator by 0.5 hours leaves the ratio unchanged. The result measures forecast accuracy. Whether a revision is worth acting on also depends on its cost.

## What was public by the cutoff?

[Elexon's definition](https://www.elexon.co.uk/bsc/glossary/national-demand-forecast/) pairs the national demand forecast (NDF) with the initial national demand outturn (INDO). Both series report publication time, delivery start, settlement date and settlement period. The experiment uses the first reported INDO value for each half-hour. It tests forecast revisions in a different national system. It does not recover the timing of earlier US releases.

1. **Keep the actual releases.** Query [NDF](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/NDF) from 12:00 to 22:00 UTC on each preceding day. This captures all three lookback windows in winter and summer. Group national records by exact publication time. Collapse identical duplicates and stop on conflicting values. Across the queried windows 7,299 editions covered the complete next day. Seven partial editions were ineligible.
2. **Choose before scoring.** At each cutoff take the most recent complete edition from the preceding three hours, including both endpoints. All half-hours in a plan come from one publication. For January 1, the 16:00 cutoff selected the December 31 release at 15:47 UTC. The [ledger](editions.csv.gz) stores the actual publication time and half-hour columns in delivery order. A later issue cannot change an earlier choice.
3. **Check the calendar.** Match each settlement period to its UTC start. The March 30 clock change produces 46 periods and October 26 produces 50. Keep the repeated hour twice with different UTC starts. No delivery day was dropped.
4. **Check both sides.** Require [INDO](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/INDO) publication at or after each period ends. The same UTC half-hour 168 hours earlier supplies the benchmark. Every one of its observations had to be published before the earliest selected forecast for that day. [Observed values and publication times](outturn.csv.gz)

## Does the result survive stricter timing?

The selected editions were 7–13 minutes old at 16:00, 12–14 minutes at 19:00 and 11–43 minutes at 22:00. Restricting all three to a maximum age of 30 minutes retains 364 days. Mean daily errors remain 2.53%, 2.45% and 2.41%. Omitting any one month leaves a 22:00 advantage over 16:00 of 0.103–0.139 percentage points.

Seven-day windows reuse days. For each of 359 complete windows, average the paired daily difference. Then average over windows. Dates at the calendar edges have less weight. Negative values favour 22:00.

| Weekly comparison | Mean difference, pp | 95% working interval, pp | Windows favouring 22:00 |
|---|---:|---:|---:|
| 22:00 minus 16:00 | −0.120 | [−0.168, −0.073] | 266 / 359 |
| 22:00 minus 19:00 | −0.040 | [−0.070, −0.010] | 213 / 359 |
| 22:00 minus prior week | −5.890 | [−6.630, −5.149] | 359 / 359 |

The working intervals use a Bartlett heteroskedasticity and autocorrelation consistent estimator on the sequence of overlapping weekly means, with 14 calendar lags and a 1.96 multiplier. The [results](results.json) also report 7 and 28 lags. All three comparisons retain their direction. These are descriptive checks on one calendar year. A different country, year or tariff could yield a different decision.

## Reproduction and attribution

Run from the repository root with Python 3.11 or newer and the project dependencies. The first three commands verify the bundled ledgers, daily scores, results, rendered panel and tests offline. To rebuild from the public feed, install Requests and run the last command. It verifies 365 daily NDF responses and 54 seven-day INDO responses against [pinned URLs and SHA-256 hashes](sources.json). The extra INDO days supply the December baseline and capture late reports. The final downloaded window extends into January 2026. The ledger keeps only the required delivery dates. A changed upstream response stops verification.

```sh
python -m gb_clock.replay --check
python -m gb_clock.panel --check
python -m unittest discover -s tests -p test_gb_clock.py
python -m pip install requests
python -m gb_clock.build .cache/gb --fetch --check
```

[Source projection](build.py) · [Scoring and intervals](replay.py) · [Regression tests](../tests/test_gb_clock.py) · [US timing evidence](../operator_clocks/)

Contains BMRS data © Elexon Limited copyright and database right 2024–2025. [BMRS open data licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). Retain the attribution and licence link when reusing the data.
