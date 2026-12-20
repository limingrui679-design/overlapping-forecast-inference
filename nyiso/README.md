# What is a newer New York load forecast worth?

[Follow the comparison into 2026](REVISION.md) with a British revision rule, New York training data and a price for changing an existing schedule.

For the **same delivery hours**, the newer NYISO file reduced average daily error by **0.27 percentage points in 2024** and **0.30 in 2025** versus the previous forecast. A comparison to demand one week earlier alone would suggest a much larger gain. The earlier operator forecast is the tougher benchmark.

| Delivery year | Eligible local days | Day-ahead error | Previous file error | Prior-week error | Seven-day windows favouring day-ahead over previous |
|---|---:|---:|---:|---:|---:|
| 2024 | 359 / 366 | 2.81% | 3.08% | 8.58% | 278 / 334 |
| 2025 | 360 / 365 | 2.70% | 3.00% | 8.76% | 282 / 336 |

The hours come directly from the [NYISO forecast archive](https://mis.nyiso.com/public/csv/isolf/20250401isolf_csv.zip) and [integrated load archive](https://mis.nyiso.com/public/csv/palIntegrated/20250401palIntegrated_csv.zip). The files supply a second way to check the [federal archive replay](../vintage/SEQUENCE.md). Both describe the same grid, so this comparison tests a different reporting channel and forecast vintage, with no claim of a second independent grid.

## How much does timing matter?

A ZIP member records a file modification time. We interpret that clock in New York local time. It cannot establish the first public posting, the first value received by EIA, or the actual delay before someone could download the file. On April 2, 2025, for example, the forecast member is dated April 1 at 07:40:18 and the load member April 3 at 00:30:02. The archive lets us screen timing anomalies and compare two forecasts of April 2.

For each delivery date D, select the first day from the file named D and the second day from the file named D−1. Require their clocks to fall on D−1 and D−2 respectively. Require the previous file and **every** matched 168-hour lagged load file to predate the newer forecast clock. Four delivery dates had a same-day forecast timestamp, removing those dates and the four following dates that would reuse them. Four more dates lost the prior-week comparison because of late load files. The gate uses no target values or EIA fields.

| Minimum clearance | Year | Complete windows | Newer minus previous, pp | 95% working interval, pp |
|---|---|---:|---:|---:|
| Strict order | 2024 | 334 | −0.280 | [−0.476, −0.085] |
| Strict order | 2025 | 336 | −0.292 | [−0.514, −0.070] |
| 16 hours | 2024 | 110 | −0.187 | [−0.429, +0.055] |
| 16 hours | 2025 | 90 | −0.224 | [−0.533, +0.086] |

Require the newer forecast to precede local midnight by more than the stated clearance, and both benchmarks to precede the newer clock by more than that clearance. Eight hours leaves both samples unchanged. Sixteen hours effectively requires a forecast before 08:00 on the previous morning. Only 300 days per year survive. Both intervals against the earlier file now include zero, while both intervals against prior-week demand stay below zero. These are sensitivity scenarios. Their samples change, so the differences do not isolate a causal effect of delay.

## Scoring and replication

1. Advance forecast rows in hourly UTC steps from local midnight and verify every wall-clock label. Sum all 11 distinct load zones with their explicit EST or EDT markers. Require 23, 24 or 25 hours as appropriate. Each EIA timestamp marks an hour **end**, so subtract an hour before joining. The extra 168 load hours from December 2023 support the first January baseline.
2. Divide the daily sum of absolute hourly errors by the daily sum of actual load and multiply by 100. The first table averages equally over local days. The second averages over complete seven-day windows inside each year. Dates near gaps enter fewer windows. Closing gaps by renumbering days would manufacture 19 windows in 2024 and 18 in 2025.
3. Apply the [calendar estimator](../overlapci/calendar.py) using the [2020–22 calibration](../results/calibration.json) with working AR(1) correlation 0.745. Check the weighted center against a direct enumeration of the windows. The intervals depend on that covariance assumption. Overlapping wins are descriptive counts.
4. Across 17,544 delivery hours, **all 17,452 positive EIA forecasts match exactly**. The other 92 are zero, distributed across four local days. Rounded NYISO loads match 17,535 EIA reports, including neither the five zero readings nor four positive discrepancies. Keep these checks separate from the timing gate. On 355 and 357 complete matched days respectively, switching to EIA forecasts and EIA outcomes changes the newer forecast's mean daily error by under 0.001 percentage point each year. The earlier file and 168-hour predictor still come from NYISO.

[50 NYISO file hashes](sources.json) · [Four 2024–25 EIA file hashes](../transfer/sources.json) · [Hourly ledger](hours.csv.gz) · [Scores and excluded dates](results.json) · [Tests](../tests/test_nyiso.py)

Run from the repository root after installing the project dependencies. The first two commands work offline. The last one rebuilds from the 54 public files, verifies their SHA-256 hashes and compares the uncompressed ledger byte for byte. To reuse existing EIA downloads, append `--eia PATH` pointing at files named as in the transfer manifest. If an upstream revision changes a hash, retain the locked result and evaluate the revision separately.

```sh
python -m nyiso.replay --check
python -m unittest discover -s tests -p test_nyiso.py
python nyiso/build.py .cache/nyiso --fetch --check
```
