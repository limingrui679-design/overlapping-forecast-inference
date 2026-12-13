# Does the start date decide the winner?

6 regions · 28 phases · 196 comparisons

Across 28 calendar offsets, the frozen interval covered 76.8% of later blocks on average. Using the most recent 24 blocks raised coverage to 79.8%, with wider intervals and a worse average interval score.

![Coverage across calendar starts, Mean coverage (%)](comparison.svg)

Dropping ERCO or ISNE changes the score leader from frozen to expanding. The 28 offsets reuse the same days, so their spread measures sensitivity to alignment.

[Interactive comparison](https://limingrui679-design.github.io/overlapping-forecast-inference/stress.html) · [EIA-930 data](https://www.eia.gov/electricity/gridmonitor/) · [Replay](replay.py) · [All results](results.json)

## How the comparison works

1. Measure 100 times the forecast absolute error minus the lag absolute error, divided by load. Average across six balancing areas on common dates. Keep that calendar fixed for each region deletion. Each block contains at least 24 complete days out of 28.
2. Start the training and test grids separately in 2020 and 2023. Shift both by 0–27 days. Discard boundary-crossing blocks. Compare training-only, expanding and last-24 empirical order statistics. An adaptive version updates tail mass by 0.05 × (0.2 − previous miss), clipped to [0.1, 0.4].
3. Each forecast uses completed blocks only. The central 80% interval score is width plus ten times distance outside. Average first within a phase, then equally over phases. The retrospective replay uses one archived vintage. Its observed coverage is descriptive under dependence.

[EIA daily ledger](../data/daily.csv.gz) · [Original year-reset schedule](../comparisons/BLOCKS.md). The new grid continues across calendar years within each split.

Run from the repository root.

```sh
python validation/replay.py --check
```

## Results by condition

### All regions

21–24 disjoint test blocks per phase. Target 80%. The score penalises width and missed blocks.

| Comparison | Coverage span | Width | Score |
|---|---:|---:|---:|
| Frozen | 62.5%–86.4% | 5.78 | 7.69 |
| Expanding | 62.5%–82.6% | 5.64 | 7.79 |
| Last 24 | 72.7%–87.0% | 6.01 | 7.96 |
| Adaptive 24 | 76.2%–81.8% | 5.97 | 8.11 |

### Omit CISO

21–24 disjoint test blocks per phase. Target 80%. The score penalises width and missed blocks.

| Comparison | Coverage span | Width | Score |
|---|---:|---:|---:|
| Frozen | 72.7%–90.9% | 6.22 | 7.90 |
| Expanding | 72.7%–90.9% | 6.08 | 7.93 |
| Last 24 | 79.2%–95.5% | 6.84 | 8.47 |
| Adaptive 24 | 78.3%–86.4% | 6.33 | 8.53 |

### Omit ERCO

21–24 disjoint test blocks per phase. Target 80%. The score penalises width and missed blocks.

| Comparison | Coverage span | Width | Score |
|---|---:|---:|---:|
| Frozen | 63.6%–90.9% | 6.85 | 8.81 |
| Expanding | 63.6%–86.4% | 6.56 | 8.74 |
| Last 24 | 69.6%–87.0% | 7.23 | 9.27 |
| Adaptive 24 | 75.0%–86.4% | 7.35 | 9.61 |

### Omit ISNE

21–24 disjoint test blocks per phase. Target 80%. The score penalises width and missed blocks.

| Comparison | Coverage span | Width | Score |
|---|---:|---:|---:|
| Frozen | 60.9%–81.8% | 5.38 | 7.85 |
| Expanding | 65.2%–81.8% | 5.40 | 7.82 |
| Last 24 | 65.2%–81.8% | 5.63 | 7.92 |
| Adaptive 24 | 72.7%–81.8% | 6.25 | 7.99 |

### Omit MISO

21–24 disjoint test blocks per phase. Target 80%. The score penalises width and missed blocks.

| Comparison | Coverage span | Width | Score |
|---|---:|---:|---:|
| Frozen | 63.6%–86.4% | 6.13 | 7.92 |
| Expanding | 69.6%–86.4% | 5.96 | 7.94 |
| Last 24 | 69.6%–87.0% | 6.29 | 8.08 |
| Adaptive 24 | 73.9%–81.8% | 6.26 | 8.26 |

### Omit NYIS

21–24 disjoint test blocks per phase. Target 80%. The score penalises width and missed blocks.

| Comparison | Coverage span | Width | Score |
|---|---:|---:|---:|
| Frozen | 54.2%–81.8% | 5.33 | 7.47 |
| Expanding | 54.2%–81.8% | 5.24 | 7.49 |
| Last 24 | 68.2%–86.4% | 5.61 | 7.55 |
| Adaptive 24 | 72.7%–81.8% | 5.87 | 7.67 |

### Omit PJM

21–24 disjoint test blocks per phase. Target 80%. The score penalises width and missed blocks.

| Comparison | Coverage span | Width | Score |
|---|---:|---:|---:|
| Frozen | 63.6%–81.8% | 5.97 | 7.79 |
| Expanding | 65.2%–77.3% | 5.82 | 7.80 |
| Last 24 | 65.2%–87.0% | 6.03 | 7.93 |
| Adaptive 24 | 73.9%–82.6% | 6.08 | 8.03 |
