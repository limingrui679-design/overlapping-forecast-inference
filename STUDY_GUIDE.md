<h1 align="center">Overlapping Forecast Inference</h1>

<p align="center"><a href="https://limingrui679-design.github.io/overlapping-forecast-inference/"><strong>Open the results explorer</strong></a> · <a href="comparisons/README.md">Reference comparison</a> · <a href=".github/workflows/verify.yml">Verification</a></p>

When a seven-day forecast comparison is updated daily, adjacent averages share six days. How much confidence should a reviewer place in the estimated advantage? This installable Python toolkit compares five intervals, preserves gaps in real calendars, and measures coverage against known simulation truths.

[Results](results/coverage.csv) · [Real calendars](results/calendar.csv) · [Registered design](PROTOCOL.md) · [Data](data/README.md) · [Verification](QUALITY.md)

![Interval coverage and width across repeated experiments](results/coverage.png)

### What happened with real forecasts?

We matched published day-ahead electricity forecasts to a same-hour, prior-week baseline across six US balancing authorities. For each complete UTC day we divided the difference in absolute errors by observed load. Negative values favour the published forecast. The 2020–22 calibration series gave a lag-one correlation of 0.745 across 1,011 consecutive day pairs. We froze that value before evaluating 2023–24. [EIA source and reconstruction](data/README.md)

Across 698 held-out days with all six regions present, 619 complete seven-day windows gave an equal-region average difference of **−4.64 percentage points** (working AR interval **−5.46 to −3.81**). Concatenating observations across missing days would create **73 artificial windows**. The longest uninterrupted run spanned 303 days and gave −4.72 points. Both estimates have explicit calendars and denominators. [All complete windows](results/calendar.csv) · [Contiguous-run comparisons](results/observed.csv)

### Inference without allocating every missing calendar day

The inference routine counts each observation’s membership in complete windows from its consecutive run. It advances the AR(1) covariance recurrence by the actual elapsed days between observations. Runtime and working memory scale with the number of observations, even when gaps span years.

On screened 2023–24 EIA series, all 21 region/window combinations reproduced the published dense-calendar point estimates and interval endpoints. In the six-region joint series there were 484 valid 28-day windows. Compressing missing dates would have created 187 additional windows. Under the frozen working correlation, the valid windows gave an effective 80.60 independent days. [EIA replay and effective sample size](comparisons/sparse-calendar.csv) · [Sparse calculation](overlapci/sparse.py)

### Which interval covered the true effect?

For 90 days, seven-day windows and a Gaussian process calibrated to the electricity data, each row below uses the same 1,000 independent simulated paths. The target mean is known. The nominal coverage is 95%.

| Method | True mean inside interval | Average width, percentage points |
|---|---:|---:|
| Independent overlapping windows | 39.5% | 1.21 |
| Disjoint windows, Student interval | 88.0% | 3.66 |
| Bartlett HAC | 79.0% | 3.14 |
| Circular bootstrap on primitive days | 81.3% | 3.13 |
| Finite-window working AR(1) | 93.6% | 4.22 |
| Known covariance reference | 94.1% | 4.43 |

The working method uses the number of windows containing each day to weight its covariance contribution. For the 93.6% estimate, the 95% Monte Carlo Wilson interval is 91.9–95.0% after rounding. Its performance depends on how well the assumed correlation tracks the data. The full study varies window length, sample size, serial correlation and innovation tails. [All 180 cells and Monte Carlo uncertainty](results/coverage.csv) · [Empirical missing-calendar experiments](results/calendar-simulation.csv)

### Run

```sh
python -m pip install -r requirements.txt
python -m pip install -e .
overlap-ci results/example.csv --width 7 --rho 0.745
make verify
make reproduce
```

For a series with gaps, call `calendar_interval(dates, losses, width=7, rho=...)`. It weights only complete calendar windows and uses elapsed time for correlations. The command-line example consumes consecutive dates and returns all five intervals. [API](overlapci) · [Checks and independent references](QUALITY.md)
