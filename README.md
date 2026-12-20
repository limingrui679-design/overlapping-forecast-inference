# Overlapping Forecast Inference

Seven-day windows share days. Regional electricity forecasts also share demand shocks. How much uncertainty does a joint forecast comparison lose when it treats the regions as independent?

**[Explore the six-region comparison →](https://limingrui679-design.github.io/overlapping-forecast-inference/)** · [Simulation study](STUDY_GUIDE.md) · [EIA source data](data/README.md)

[![Six by six training correlation matrix paired with held-out working intervals for a seven-day forecast comparison across six EIA balancing authorities.](comparisons/regional.png)](https://limingrui679-design.github.io/overlapping-forecast-inference/)

[Test future four-week predictions](https://limingrui679-design.github.io/overlapping-forecast-inference/blocks.html) · [22 later periods](comparisons/BLOCKS.md)

**[What the Texas total hides](https://limingrui679-design.github.io/overlapping-forecast-inference/texas.html)** · [Study and sources](operator_clocks/ZONES.md). On December 18 the same forecast update moved the system total by 0.48% and the eight zones by 1.02% before offsets. Try all 276 pairs of publication times and change the cost of local mismatches.

**[Should New York adopt a British rule for revising load plans?](nyiso/REVISION.md)** On 297 overlapping weeks in January–November 2026, the British rule changed 128 daily plans against 326 for full revision. At a modelled change cost of 0.10 the British rule had lower average loss, but the adjusted intervals against full revision all included zero. [See how the preferred plan changes with cost](nyiso/REVISION.md#what-would-change-the-decision).

**[Shift the calendar ↗](https://limingrui679-design.github.io/overlapping-forecast-inference/stress.html)** · 6 regions · 28 phases · 196 comparisons

Across 28 calendar offsets, the frozen interval covered 76.8% of later blocks on average. Using the most recent 24 blocks raised coverage to 79.8%, with wider intervals and a worse average interval score. [Methods and results](validation/README.md)

**[Test regional transfer ↗](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html)** · 14 grid operators · 28 calendar offsets · 3 reporting lags

In eight new regions with a 28-day reporting delay, frozen source intervals cover 59.76% of future blocks. Rolling local intervals cover 77.32%. A wider envelope reaches 83.61% at a slightly worse interval score. [Methods and results](transfer/README.md)

[**How much does the block calendar matter?**](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html#alignment) Keeping test dates and release cutoffs fixed, counting history backwards from the first test block reduced rolling coverage from 77.32% to 76.34% in the eight new regions at a 28-day delay. The score improved from 17.36 to 17.15. [Compare all 1,176 matched settings](transfer/ALIGNMENT.md).

**[Which grids benefit from updating?](vintage/SEQUENCE.md)** Across 25 forecast starts in 2025–26, a rolling interval scored better in nine of 14 regions. Using only reports available before each start lowered the pooled score from 15.98 to 13.85 on 340 matched outcomes. Removing AZPS, SWPP and TVA together reverses the result. [Explore the release comparison ↗](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html#sequence)

**[Does waiting improve the forecast?](gb_clock/)** Across all 365 days of 2025 in Great Britain, the national demand forecast available by 22:00 averaged 2.41% error, compared with 2.53% at 16:00. In the fourth quarter the 19:00 forecast was more accurate than the 22:00 forecast. [Compare quarters ↗](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html#gb-clock)

Contains BMRS data © Elexon Limited copyright and database right 2024–2025. [Licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/)

**[Which forecast could you have used yesterday?](operator_clocks/)** New England’s 2025 forecasts created the previous day averaged 3.27% error, compared with 2.36% for the federal archive on the same 364 days. In Texas, 120 timestamped releases let us compare all 24 prior-day editions across five dates. The last edition beat the first on three. [Explore quarterly and daily comparisons ↗](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html#operator-clocks)

**[How much does a newer forecast help?](nyiso/)** Across 719 New York delivery days in 2024–25, the day-ahead forecast beat the previous operator file in 560 of 670 complete seven-day windows. Requiring 16 hours of clearance between file clocks leaves only 200 windows, and both annual working intervals include zero. [File timestamps and benchmarks](nyiso/results.json)

**[Would revisions change the verdict?](vintage/)** Seven dated EIA-930 snapshots let us reconstruct what was available before each forecast. Seven of 68 paired block outcomes changed by December 14. None crossed an interval boundary. Updating with available local history lowered the later interval score from 15.33 to 15.03 at the same coverage (54/68).

The gain reverses when the final period is omitted. Keep the frozen baseline in the comparison.

## A 50% difference in interval width

| 2023–24 working model | Equal-region estimate | 95% interval, percentage points |
| --- | ---: | ---: |
| Independent regions | −4.64 | −5.18 to −4.09 |
| Regional covariance | −4.64 | −5.45 to −3.82 |

The published day-ahead forecasts had lower absolute loss than the same-hour prior-week baseline over 619 valid seven-day windows. Both intervals retain all calendar gaps. Accounting for regional covariance measured on 1,043 earlier dates widens the interval by **50.3%**. The corresponding diagnostic ratio calculated from held-out observations is 1.59 in 2023 and 1.61 in 2024. The working model uses the same temporal correlation for all region pairs. [Method and nine comparisons](comparisons/REGIONAL.md) · [Machine-readable intervals](comparisons/regional.csv)

## How much does overlap matter?

In 1,000 simulated calibration-matched paths of 90 days, treating overlapping weekly windows as independent covered the known truth 39.5% of the time. Accounting for finite-window weights under the fitted AR(1) process raised coverage to 93.6% at a nominal 95% level. [Compare processes, intervals and window widths](https://limingrui679-design.github.io/overlapping-forecast-inference/coverage.html) · [Full study and commands](STUDY_GUIDE.md)

```sh
python -m pip install -r requirements.txt
python -m pip install -e .
python -m comparisons.regional
make verify
make reproduce
```
