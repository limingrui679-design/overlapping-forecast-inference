# Will an 80% interval travel to a new grid?

14 grid operators · 28 calendar offsets · 3 reporting lags

In eight new regions with a 28-day reporting delay, frozen source intervals cover 59.76% of future blocks. Rolling local intervals cover 77.32%. A wider envelope reaches 83.61% at a slightly worse interval score.

[**How much does the block calendar matter?**](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html#alignment) Keeping test dates and release cutoffs fixed, counting history backwards from the first test block reduced rolling coverage from 77.32% to 76.34% in the eight new regions at a 28-day delay. The score improved from 17.36 to 17.15. [Compare all 1,176 matched settings](ALIGNMENT.md).

![Coverage and the price of wider intervals, Coverage (%)](comparison.svg)

SWPP has just 41.59% rolling coverage. A shift adjustment reaches 69.13% there but weakens coverage across regions. The shift checks are exploratory. Reporting lags are scenarios applied to historical files.

[Interactive comparison](https://limingrui679-design.github.io/overlapping-forecast-inference/transfer.html) · [EIA Grid Monitor](https://www.eia.gov/electricity/gridmonitor/) · [Replay](replay.py) · [All results](results.json)

## How the comparison works

1. For each complete UTC day, subtract the prior-week benchmark’s absolute error from the operator forecast’s absolute error. Divide by daily load and multiply by 100. Average over 28-day blocks with at least 24 eligible days.
2. Pool the six original operators in 2020–22 for the source interval. Start local histories in 2023. Test January 2025 through June 2026 using only blocks closed by the assumed reporting cutoff. Shift every starting date through 28 calendar phases.
3. Compare the last 24 released blocks with frozen local and source intervals. Shrink endpoints toward a 12-block source prior. The exploratory shift uses the median of the last four blocks minus the rolling median and the envelope spans both bands. Score width plus ten times the miss distance.

[EIA source lock](sources.json) · [Daily comparisons](daily.csv.gz) · [Coverage counts](coverage.json) · [Original ledger](../data/)

Save the eight files under their locked names, then run `python transfer/prepare.py FOLDER`. July–December 2022 supplies the prior-week boundary. The joined archive matches 4,308 overlapping region-days. Endpoints are empirical quantiles using the existing rank rule. The frozen local interval freezes at the test boundary. Condition summaries average within phase and then equally across phases and regions. Calendar phases reuse observations. The archive cannot reconstruct unobserved vintage revisions.

Run from the repository root.

```sh
python transfer/replay.py --check
```

## Results by condition

### Unseen · 28 d delay

8 operators. 17–19 test blocks per region and phase. Target 80%. Lower interval score is better.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 59.76 | 8.68 | 24.86 |
| Local frozen | 66.91 | 8.30 | 20.90 |
| Rolling local | 77.32 | 11.05 | 17.36 |
| Shrinkage | 74.69 | 10.26 | 18.48 |
| Shifted | 66.62 | 11.05 | 19.30 |
| Envelope | 83.61 | 13.41 | 17.47 |

### Unseen · 0 d delay

8 operators. 17–19 test blocks per region and phase. Target 80%. Lower interval score is better.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 59.76 | 8.68 | 24.86 |
| Local frozen | 69.09 | 8.65 | 20.15 |
| Rolling local | 78.59 | 11.25 | 16.57 |
| Shrinkage | 74.99 | 10.39 | 17.66 |
| Shifted | 72.68 | 11.25 | 17.62 |
| Envelope | 86.70 | 13.62 | 16.55 |

### Unseen · 84 d delay

8 operators. 17–19 test blocks per region and phase. Target 80%. Lower interval score is better.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 59.76 | 8.68 | 24.86 |
| Local frozen | 66.59 | 8.03 | 20.61 |
| Rolling local | 76.31 | 10.65 | 17.77 |
| Shrinkage | 73.97 | 10.00 | 18.92 |
| Shifted | 65.93 | 10.65 | 20.12 |
| Envelope | 82.20 | 12.76 | 17.89 |

### Original · 28 d delay

6 operators. 14–19 test blocks per region and phase. Target 80%. Lower interval score is better.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 71.27 | 8.68 | 18.69 |
| Local frozen | 84.88 | 9.54 | 11.86 |
| Rolling local | 86.13 | 9.95 | 12.10 |
| Shrinkage | 81.23 | 9.52 | 13.23 |
| Shifted | 75.09 | 9.95 | 14.92 |
| Envelope | 89.04 | 11.50 | 12.98 |

### Original · 0 d delay

6 operators. 14–19 test blocks per region and phase. Target 80%. Lower interval score is better.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 71.27 | 8.68 | 18.69 |
| Local frozen | 84.60 | 9.47 | 11.94 |
| Rolling local | 87.06 | 9.98 | 11.86 |
| Shrinkage | 81.21 | 9.54 | 13.00 |
| Shifted | 79.36 | 9.98 | 13.88 |
| Envelope | 91.34 | 11.50 | 12.56 |

### Original · 84 d delay

6 operators. 14–19 test blocks per region and phase. Target 80%. Lower interval score is better.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 71.27 | 8.68 | 18.69 |
| Local frozen | 83.03 | 9.18 | 11.65 |
| Rolling local | 86.07 | 9.88 | 11.97 |
| Shrinkage | 81.36 | 9.48 | 13.17 |
| Shifted | 73.44 | 9.88 | 15.52 |
| Envelope | 89.66 | 11.60 | 13.11 |

### AZPS · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 46.24 | 8.68 | 40.06 |
| Local frozen | 47.62 | 10.38 | 39.93 |
| Rolling local | 71.69 | 15.72 | 27.10 |
| Shrinkage | 64.61 | 13.37 | 29.41 |
| Shifted | 62.03 | 15.72 | 29.73 |
| Envelope | 75.79 | 19.91 | 29.39 |

### BPAT · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 92.87 | 8.68 | 8.99 |
| Local frozen | 90.54 | 6.71 | 7.23 |
| Rolling local | 86.45 | 6.38 | 7.24 |
| Shrinkage | 91.31 | 7.14 | 7.58 |
| Shifted | 78.37 | 6.38 | 9.07 |
| Envelope | 89.58 | 7.29 | 7.94 |

### DUK · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 62.12 | 8.68 | 23.15 |
| Local frozen | 71.10 | 8.50 | 16.56 |
| Rolling local | 82.07 | 11.59 | 16.66 |
| Shrinkage | 78.56 | 10.62 | 17.26 |
| Shifted | 65.48 | 11.59 | 18.68 |
| Envelope | 85.36 | 13.59 | 16.86 |

### FPL · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 82.42 | 8.68 | 14.08 |
| Local frozen | 68.46 | 5.90 | 15.73 |
| Rolling local | 78.37 | 8.15 | 14.41 |
| Shrinkage | 80.88 | 8.33 | 14.23 |
| Shifted | 63.01 | 8.15 | 16.09 |
| Envelope | 82.98 | 9.72 | 14.81 |

### PACE · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 47.85 | 8.68 | 14.49 |
| Local frozen | 85.15 | 5.31 | 6.14 |
| Rolling local | 86.18 | 5.36 | 6.10 |
| Shrinkage | 87.93 | 6.47 | 7.55 |
| Shifted | 81.82 | 5.36 | 6.94 |
| Envelope | 86.58 | 5.83 | 6.47 |

### SOCO · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 68.02 | 8.68 | 27.23 |
| Local frozen | 79.08 | 11.17 | 19.54 |
| Rolling local | 89.97 | 14.86 | 19.83 |
| Shrinkage | 82.09 | 12.80 | 20.38 |
| Shifted | 64.59 | 14.86 | 23.68 |
| Envelope | 92.07 | 17.60 | 20.84 |

### SWPP · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 18.84 | 8.68 | 41.05 |
| Local frozen | 20.64 | 8.98 | 39.72 |
| Rolling local | 41.59 | 11.65 | 26.05 |
| Shrinkage | 32.75 | 10.66 | 29.35 |
| Shifted | 69.13 | 11.65 | 20.59 |
| Envelope | 71.90 | 15.53 | 21.57 |

### TVA · 28 d delay

Unseen group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 59.70 | 8.68 | 29.83 |
| Local frozen | 72.70 | 9.49 | 22.33 |
| Rolling local | 82.23 | 14.69 | 21.49 |
| Shrinkage | 79.39 | 12.69 | 22.04 |
| Shifted | 48.53 | 14.69 | 29.63 |
| Envelope | 84.59 | 17.83 | 21.87 |

### CISO · 28 d delay

Original group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 2.35 | 8.68 | 50.25 |
| Local frozen | 67.97 | 9.85 | 13.21 |
| Rolling local | 77.86 | 9.96 | 11.39 |
| Shrinkage | 47.16 | 9.53 | 19.24 |
| Shifted | 79.83 | 9.96 | 13.06 |
| Envelope | 89.36 | 11.71 | 12.26 |

### ERCO · 28 d delay

Original group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 81.03 | 8.68 | 12.76 |
| Local frozen | 75.87 | 7.94 | 12.39 |
| Rolling local | 79.54 | 10.02 | 14.99 |
| Shrinkage | 80.58 | 9.57 | 14.09 |
| Shifted | 67.56 | 10.02 | 14.78 |
| Envelope | 81.83 | 11.54 | 14.55 |

### ISNE · 28 d delay

Original group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 79.63 | 8.68 | 17.79 |
| Local frozen | 87.68 | 11.40 | 14.46 |
| Rolling local | 87.68 | 12.01 | 15.09 |
| Shrinkage | 86.11 | 10.90 | 15.25 |
| Shifted | 77.59 | 12.01 | 20.12 |
| Envelope | 89.04 | 14.02 | 16.26 |

### MISO · 28 d delay

Original group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 89.92 | 8.68 | 9.21 |
| Local frozen | 92.44 | 8.02 | 8.52 |
| Rolling local | 91.06 | 8.10 | 8.65 |
| Shrinkage | 93.06 | 8.29 | 8.67 |
| Shifted | 78.79 | 8.10 | 10.71 |
| Envelope | 92.20 | 9.13 | 9.53 |

### NYIS · 28 d delay

Original group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 85.16 | 8.68 | 12.67 |
| Local frozen | 91.36 | 10.76 | 12.89 |
| Rolling local | 92.12 | 10.81 | 12.86 |
| Shrinkage | 90.36 | 10.10 | 12.64 |
| Shifted | 75.72 | 10.81 | 18.33 |
| Envelope | 93.25 | 12.68 | 14.53 |

### PJM · 28 d delay

Original group. The envelope spans both the rolling and shifted intervals.

| Comparison | Covered (%) | Width | Score |
|---|---:|---:|---:|
| Source | 89.52 | 8.68 | 9.44 |
| Local frozen | 93.95 | 9.24 | 9.70 |
| Rolling local | 88.55 | 8.78 | 9.60 |
| Shrinkage | 90.11 | 8.75 | 9.50 |
| Shifted | 71.06 | 8.78 | 12.49 |
| Envelope | 88.55 | 9.92 | 10.73 |
