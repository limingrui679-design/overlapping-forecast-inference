# When a statewide forecast masks a regional change

For **December 18, 2026** delivery, the 21:30 forecast from December 17 changed the earlier plan by 0.48% after offsetting changes across Texas and 1.02% before offsets. A 1% rule would keep the original plan in the first case and replace it in the second. At 14:00 on the delivery day, increases of 515.8 MW and decreases of 845.2 MW left only 329.4 MW of net change.

[Try the comparison](https://limingrui679-design.github.io/overlapping-forecast-inference/texas.html) · [All dates, omissions and time pairs](zone_decisions.json) · [Matched panel](zone_hours.csv.gz) · [Source hashes](zone_sources.json)

## Follow the clock

The delivery dates are December 13–18. For each date take the last edition strictly before 16:00 and 22:00 **on the previous day** in America/Chicago. They were published at 15:30 and 21:30. Every forecast covers all 24 hours. The matching observations appeared at 05:50 on the day after delivery. The comparison transfers a [British trigger](../gb_clock/DECISION.md) and its cost of 0.10 per unit of movement to hourly Texas plans. The two local variants are exploratory.

For each hour sum the signed changes in the eight weather zones. Sum the absolute values of these 24 totals to get **net movement**. For **gross movement**, take the absolute value in each zone before adding. Divide either quantity by the total earlier forecast. The triangle inequality guarantees that a net trigger cannot fire alone.

| Delivery | Net movement | Gross movement | Zones with ≥1% change |
|---|---:|---:|---:|
| Dec 13 | 0.130% | 0.604% | 3 |
| Dec 14 | 0.415% | 0.937% | 5 |
| Dec 15 | 0.252% | 0.619% | 2 |
| Dec 16 | 0.506% | 0.980% | 3 |
| Dec 17 | 1.031% | 1.756% | 6 |
| Dec 18 | 0.478% | 1.015% | 4 |

The third column of numbers applies the same threshold to each zone's own forecast volume. All three decisions use only forecasts and their publication times.

## What counts as a loss?

Charge one unit per unit of absolute error and 0.10 per unit of movement. In the system calculation, offset signed errors and signed adjustments separately within each hour. In the local calculation, take magnitudes before summing across zones. Divide by the same total metered zone demand and multiply by 100. Weight the six daily percentages equally.

| Action | System loss | Local loss |
|---|---:|---:|
| Hold the original plan | 1.0830 | 2.8200 |
| Always use the later plan | 0.9676 | **2.5436** |
| Net movement reaches 1% | 0.9318 | 2.7179 |
| Gross movement reaches 1% | **0.9217** | 2.6438 |
| Decide separately in each zone | 0.9848 | 2.5653 |

Blending these columns makes the tradeoff explicit. For local weight below **31.42%** (rounded), the gross trigger gives the smallest loss. Above it, full replacement does. This is an indifference point for a specified loss on six dates. Estimating an operator's actual costs would require other records.

### Which observations change the conclusion?

- Omit December 18 and the two whole-plan triggers coincide. Omit December 14 and full replacement wins on system loss. Omit December 17 and separate zone decisions win on local loss.
- The two triggers disagree on **611 of 1,656** date and edition-pair combinations. There is at least one disagreement in **180 of 276** pairs. Every comparison reuses the same 144 delivery hours. No independent-sample count or seasonal interval follows from those totals.
- Each loss is a linear function of the local weight. The [solver](zone_decisions.py) evaluates exact pairwise crossings and adjacent intervals, retaining endpoint ties. The [alternative calculation](../tests/test_zone_decisions.py) works directly on a four-dimensional array and checks the endpoints and interior of each segment for every clock pair.

## Recover the data

The original and next snapshots of ERCOT's [forecast](https://www.ercot.com/mp/data-products/data-product-details?id=NP3-561-CD) and [actual load](https://www.ercot.com/mp/data-products/data-product-details?id=NP6-345-CD) catalogs overlap. Join on public document ID and reject conflicting entries. Retain every delivery date with 24 previous-day editions and one following-day load report. Of 150 ZIPs, 125 match the [earlier study](README.md) byte for byte. Twenty-four later forecasts and one new load report add December 18.

The [builder](zone_source.py) keys each column by name. South Central and Southern switch positions between the two reports. It requires forecast zones to sum exactly and allows 0.02 MW for rounding the reported load total. Each daily denominator sums the zones directly. The original projections remain unchanged.

Run from the repository root with the listed dependencies.

```sh
python -m operator_clocks.zone_decisions --check
python -m unittest discover -s tests -p test_zone_decisions.py
```

To verify the ZIPs, point the builder at a folder of the original report filenames. The download option requires requests. ERCOT rotates the public catalog and individual links expire. The projection, snapshots and comparison checks run offline after dependencies are installed.

```sh
python -m operator_clocks.zone_source /path/to/ercot
python -m operator_clocks.zone_source /path/to/ercot --fetch
```

PublishDate documents these specific reports. The federal series does not identify which original edition entered each hour. Data for other operators require separate checks.
