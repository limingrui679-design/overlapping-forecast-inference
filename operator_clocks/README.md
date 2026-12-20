# Which forecast could you have used yesterday?

In New England, switching from the federal archive to forecasts created on the preceding local date raises mean daily error from **2.36% to 3.27%** across 364 comparable days. Both outperform the previous week. In Texas we can go one step further and compare actual **publication** times, but only on five complete delivery dates.

[New England hourly data](new_england.csv.gz) · [Texas issue–target pairs](texas.csv.gz) · [All results](results.json) · [Source hashes](sources.json) · [Tests](../tests/test_operator_clocks.py)

## New England • creation time

We use the [ISO New England system-load chart](https://www.iso-ne.com/isoexpress/charts) and the [EIA-930 archive for ISNE](../transfer/sources.json). Every timestamp carries a UTC offset. The ISO chart's `priorDay` and `forecast` series both include `CreationDate`. We require a prior-day forecast to have been created on the previous New York calendar date. This screen confirms creation timing. It cannot establish when a user first downloaded the file.

| 2025 delivery period | ISO prior day | EIA forecast field | Demand 168 hours earlier |
|---|---:|---:|---:|
| Jan–Mar | 2.91% | 2.03% | 9.32% |
| Apr–Jun | 3.42% | 2.37% | 12.00% |
| Jul–Sep | 3.71% | 2.53% | 16.33% |
| Oct–Dec | 3.03% | 2.53% | 8.14% |
| All 364 complete days | **3.27%** | **2.36%** | **11.47%** |

**Why the two forecast columns differ.** At 03:00 Eastern on January 7, the prior-day value was 13,660 MW. The ISO `forecast` field and EIA both report 13,840 MW. The ISO assigns that second series a creation time of 09:08:10 on January 7. Numerical agreement identifies matching values. It does not date EIA's original receipt or prove which release supplied them.

- All 8,760 EIA forecasts equal the ISO `forecast` field. The ISO timestamps that field at or after the start of 5,036 delivery hours, including 216 on the next local day. We use it for comparison only.
- Of 8,759 hours with a qualifying `priorDay` value, 5,650 differ from EIA. In 3,854 of those hours the alternative ISO timestamp falls at or after delivery starts. The prior-day stream omits the first 01:00 during the November 2 clock change. Exclude all 25 hours of that local date. Keep the complete 23-hour spring day.
- Average twelve five-minute `actual.LoadMw` readings for each delivery hour. EIA reports hour ends, so subtract one hour before joining. Of 8,758 EIA loads present, 8,756 equal the rounded operator figure. On the 362 complete days with both outcomes, swapping the outcome changes each mean daily error by less than 0.001 percentage point. Keep the prior-week predictor fixed using the same UTC hour in historical ISO loads. The ISO chart provides no publication time for those observations.
- Divide the sum of absolute hourly errors by total daily load, then average equally across local days. For weekly comparisons, average within each of the 352 contiguous seven-day windows and weight windows equally. Applying the [calendar estimator](../overlapci/calendar.py) with the [2020–22 working correlation](../results/calibration.json) of 0.745 gives a prior-day minus EIA difference of **+0.903 percentage points** (95% working interval +0.590 to +1.216). Against the prior week the difference is **−8.348 points** (−10.590 to −6.107). The intervals account for shared days under the stated covariance model. They describe one grid and one year.

## Texas • publication time

[Extend the frozen five-day run to six days and eight zones](ZONES.md). The December 20 catalog adds December 18 delivery. The figures below preserve the original sample for comparison.

ERCOT's [hourly forecast](https://www.ercot.com/mp/data-products/data-product-details?id=NP3-561-CD) and [actual load](https://www.ercot.com/mp/data-products/data-product-details?id=NP6-345-CD) catalogs provide `PublishDate` with an explicit offset. Intersect **every** date having 24 preceding-day issues, the realised load and the preceding week's load in the captured catalogs. This yields December 13–17, 2026. We compare each of 24 editions against the same 24 delivery hours on each date. That gives 2,880 pairs but only 120 distinct hourly outcomes and five days.

| Prior-day publication, Central | 00:30 | 05:30 | 12:30 | 18:30 | 23:30 | Prior week |
|---|---:|---:|---:|---:|---:|---:|
| Mean daily error | 1.258% | 1.070% | 1.022% | 1.046% | 0.823% | 6.131% |

The last issue beat the first on **three of five dates**. The [full table](results.json) retains all 24 issue hours, including reversals. Five dates reveal how revisions affected those decisions. They cannot establish a seasonal pattern or support a seven-day interval.

Use system totals in MW, with hour ending 1 mapped to 00:00. Require the lagged actual file to predate the forecast, the forecast to precede delivery, and the observed file to follow the delivery hour. Match each clock to an original catalog entry. This comparison covers the Texas operator's own forecasts. It does not identify which issue entered EIA.

## Reproduce

Run from the repository root after installing its dependencies. Both checks run offline in CI. The replay verifies the projected ledgers, both captured ERCOT catalogs and the EIA manifest.

```sh
python -m operator_clocks.replay --check
python -m unittest discover -s tests -p test_operator_clocks.py
```

To check original inputs, the [builder](build.py) uses 186 two-day ISO chart requests including seven warm-up days, the two 2025 federal files and 130 ERCOT ZIPs (120 forecasts and ten load reports). It compares the SHA-256 of ordered ISO values and timestamps, exact federal files and exact Texas archives. ISO requests use the public `systemload` endpoint with parameters recorded in the builder. Only the three named series enter the projection.

```sh
python -m pip install requests
python -m operator_clocks.build .cache/clock-inputs --fetch --check
python -m operator_clocks.build .cache/clock-inputs --fetch --check --new-england-only
```

The [forecast catalog](ercot12312.json.gz) and [actual catalog](ercot13101.json.gz) captured on December 19 retain document IDs, publication and expiration dates. ERCOT rotates these public files. After expiration, the full source check needs cached original ZIPs in `ercot/`. The last command checks just the New England upstream inputs and retains the published Texas projection. Append `--eia FOLDER` to reuse the existing 2025 federal downloads. A changed source must be evaluated separately.

[New York modification-time comparison](../nyiso/) · [14-grid report versions](../vintage/SEQUENCE.md)
