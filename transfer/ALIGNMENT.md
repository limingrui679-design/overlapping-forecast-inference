# Does restarting the calendar change the choice of interval?

**The best average method was unchanged in all six group and delay comparisons. Individual operators were more sensitive.** Of 42 operator and delay combinations, 12 changed which method had the lowest mean score. At SWPP with a 28-day delay, the shifted interval scored best on the original calendar. After alignment its score rose from 20.585 to 22.758, above the envelope’s 21.828.

[Explore matched calendars](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html#alignment) · [Inspect SWPP](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html?area=SWPP&delay=28&method=5#alignment) · [Original estimates](results.json) · [Paired results](alignment.json) · [Replay](alignment.py)

## A 731-day boundary

The [original comparison](replay.py) starts local history on January 1, 2023 plus an offset of 0–27 days. It keeps only complete 28-day blocks ending by January 1, 2025. Test blocks restart at January 1, 2025 plus the same offset. The two January boundaries are 731 days apart, or 26 four-week blocks plus three days.

| Starting offset | Historical blocks that fit before screening | Gap before first test | Region and offset pairs |
|---|---:|---:|---:|
| 0–3 days | 26 | 3 days | 56 |
| 4–27 days | 25 | 31 days | 336 |

The alternative counts backwards from each first test start, admitting only whole blocks starting on or after January 1, 2023. Equivalently, the historical starting offset is (731 + test offset) modulo 28. For every one of the 392 region and offset pairs the last eligible historical block now ends at the first test boundary. No test block moves. Repartitioning can change both which observations enter a block and which blocks are recent enough to use.

**Information available at each decision.** A block covers its start date through day 27 inclusive. The exclusive end plus the assumed delay must be on or before the forecast start. A later phase can therefore include early January 2025 days in a rolling history only when the entire block has cleared that cutoff. The local frozen rule still freezes at January 1, 2025 minus the delay, even for later phases. The pooled 2020–22 source interval stays identical in both runs. The 3- and 31-day gaps describe calendar geometry before any reporting delay.

## Rolling local results

Average coverage targets 80%. Lower interval scores are better. The last column shows the change in mean score, aligned minus original, after dropping one operator at a time. These ranges describe sensitivity to the operators in the sample.

| Regions | Delay | Original coverage | Aligned coverage | Original score | Aligned score | Omit one operator |
|---|---:|---:|---:|---:|---:|---:|
| Eight new | 0 days | 78.592% | 77.806% | 16.569 | 16.241 | −0.392 to −0.117 |
| Eight new | 28 days | 77.318% | 76.344% | 17.362 | 17.146 | −0.286 to −0.008 |
| Eight new | 84 days | 76.307% | 75.841% | 17.772 | 17.915 | +0.101 to +0.178 |
| Six original | 0 days | 87.064% | 86.647% | 11.862 | 11.952 | +0.035 to +0.141 |
| Six original | 28 days | 86.135% | 86.398% | 12.096 | 12.158 | +0.013 to +0.107 |
| Six original | 84 days | 86.069% | 86.605% | 11.968 | 11.974 | −0.025 to +0.035 |

For eight new operators with a 28-day delay, **coverage fell while the score improved**. Across 224 region and offset pairs, the mean width rose slightly from 11.050 to 11.052 points. Mean distance outside the interval, assigning zero to a covered block, fell from 0.631 to 0.609 points. This reduction matters because the score adds ten times the miss distance to the width. The envelope still cleared 80% with coverage of 82.95%, at a higher score of 17.256.

Across the full 14 × 28 × 3 grid, all **1,176 rolling summaries** changed in width. Coverage changed in 407 cells, with 51 reaching the 80% target and 78 falling below it. Scores improved in 605 cells and worsened in 571. At the individual test-block level, 244 misses became hits and 330 hits became misses. Changes in opposite directions can cancel within one cell.

## What stayed fixed

- Each daily value is 100 times the difference between operator and prior-week absolute errors divided by load. The [locked inputs](sources.json), [source ledger](../data/), 24-hour filter, peak screen, minimum of 24 eligible days per block, and all six rules follow the [original specification](README.md).
- Each offset has disjoint test blocks starting in January 2025 and ending by July 1, 2026 exclusive. The 7,104 region and block observations recur under three delays, giving 21,312 paired evaluations. Adjacent offsets share dates. The comparisons are descriptive and the delays are modeled assumptions. The [vintage study](../vintage/README.md) separately examines actual release files.
- Average the block metrics inside each operator, offset and delay first. Then weight offsets and operators equally. The archive rounds cell statistics to seven decimals and group means to six. Method choices compare averages across all offsets for each region or group and delay. A lower score on these dates alone does not establish a prospective choice rule.

## Reproduction

From the repository root, Python 3.11 or later runs the matched replay using only the standard library. The first two commands verify that the published estimates are reproduced from both daily ledgers before comparing alternative histories. The new replay independently rebuilds the original interval bands, checks every archived statistic, and verifies the backward schedule against forward modular arithmetic. It writes no files in check mode.

```sh
python transfer/replay.py --check
python -m transfer.alignment --check
python -m unittest discover -s tests -p test_alignment.py
node --test tests/alignment.test.cjs
```

Run `python -m transfer.alignment` to regenerate the two identical aggregate downloads. In each grid row, `archive` and `aligned` follow the six listed methods. Their values are coverage as a fraction, mean width and mean interval score. The paired `switches` count newly covered and newly missed blocks in that order. The original archive remains unchanged.
