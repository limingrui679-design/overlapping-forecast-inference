# Which grids benefit from updating a forecast interval?

Using only releases available before each forecast, updating the local band beat freezing it in **nine of 14** grid regions. A single average masks concentrated gains: remove AZPS, SWPP and TVA together and the frozen band wins. Keep both as benchmarks for a new grid.

| Origin year | Paired blocks | Frozen: covered | Updated: covered | Frozen score | Updated score |
|---|---:|---:|---:|---:|---:|
| 2025 | 190 | 143 | 154 | 16.758 | 15.098 |
| 2026 | 150 | 122 | 134 | 15.001 | 12.271 |
| Both | 340 | 265 | 288 | 15.983 | 13.851 |

Scores use December 14 outcomes on matched days, one vote per eligible operator-block. Ten of 350 pairs had fewer than 24 common days. Updated coverage rose from 77.9% to 84.7%, above the 80% target. The lower score accounts for both misses and width. Equal weighting by operator gives a 2.284 point advantage, compared with 2.131 by block.

## What can reverse the ranking?

| Omit from scoring | Comparisons | Smallest gain for updating | Nonpositive gains |
|---|---:|---:|---:|
| One start across all grids | 25 | +1.686 | 0 |
| Three consecutive starts (84 days) | 23 | +0.795 | 0 |
| One operator | 14 | +1.047 | 0 |
| Two operators | 91 | +0.308 | 0 |
| Three operators | 364 | −0.134 | 1 |

The largest individual gains were SWPP (+18.608), AZPS (+9.739) and TVA (+5.062). Frozen intervals scored better in SOCO, ISNE, ERCO, FPL and NYIS. Exclusion sets overlap. These are descriptive stress tests, not probabilities. This longer study uses different dates, histories and feedback rules than the five-start pilot; it is not an independent replication of those five dates.

## Revisions and changing coverage

- **Matched days:** 326 of the 340 scored pairs have two different release dates. The final 14 use December 14 twice, so they contain no revision information. Of the 326, 29 outcomes changed; none moved across a live interval boundary. The live score over all 340 moved from 13.846 to 13.851.
- **Changed inputs:** Feeding revised reports back into past updates changes 18 of the 340 live bounds and produces a hindsight score of 13.858. The seed history remains fixed.
- **Each release's own sample:** 18 of 350 pairs changed which days were eligible. The later sample scores 343 blocks instead of 340; updated coverage is 290/343, versus 288/340 initially. Do not attribute the extra hits to a new model.

## How the clock works

1. **Pin the information set.** Index the 104 [PUDL EIA-930 versions](https://zenodo.org/api/records/22525116/versions?size=25) through December 14, 2026 by their UTC creation dates. A file enters the replay only the next day. Its nominal publication date can be earlier. [Release ledger](releases.json) · [Raw reconstruction](build_ledger.py).
2. **Start both methods together.** For each of the 14 operators, take nonoverlapping four-week blocks starting January 1, 2023 from the December 27, 2024 archive. Keep the latest 24 eligible blocks (23 for FPL). Freeze one band. For the other, replace the oldest value with each newly available block, keeping exactly the same number of observations.
3. **Score forward.** Issue 25 intervals at four-week steps from January 1, 2025 to November 4, 2026. Capture each outcome in the first indexed release at least seven days after its 28-day block closes. Retain that reading for future updates. No later revision can affect either prediction. This is an archive-based policy, not a reconstruction of an operator's original issue log.
4. **Pair the days.** Within a single archive, compare the archived operator forecast and the same UTC hour a week earlier against measured demand. For each complete day, sum the operator's absolute errors minus the lag benchmark's and divide by daily demand, in percent. Keep positive hourly values up to 2,000,000 MW. Average over at least 24 complete days per block. Each archive supplies its own lagged values even across half-year boundaries.
5. **Separate two kinds of revision.** To test changes in scoring, evaluate both predictions on the intersection of valid days in the initial and December reports. This paired sample is retrospective; the JSON also reports the live band's score using all eligible days in each release separately. To test changes to training, replace only previously admitted observations with December values on the same dates, retaining the initial value if missing. This last band is a hindsight diagnostic, never a live forecast.

The nominal 80% band takes the second-smallest and second-largest historical values. The interval score is width plus ten times the distance outside the band; lower is better. These are empirical bounds, not a guarantee of 80% coverage. Omitting an origin or an operator changes scoring only. Other predictions retain the observations available to them at the time.

## Reproduce

The offline comparison uses Python 3.11+ and the bundled daily ledger. From the repository root:

```sh
python vintage/sequence.py --check
python -m unittest discover -s tests -p test_sequence.py
```

To rebuild the ledger, install pandas and run the commands below. The 38 distinct ZIP files total about 546 MB. Downloads are cached by verified file; rerun after an interrupted connection. The checker compares the uncompressed CSV, independent of gzip packaging.

```sh
python vintage/fetch.py ../eia930-releases
python vintage/build_ledger.py ../eia930-releases --check
```

[All predictions, exclusions and sensitivity checks](sequence.json) · [Forecast code](sequence.py) · [Leakage tests](../tests/test_sequence.py) · [Five-origin pilot](README.md)
