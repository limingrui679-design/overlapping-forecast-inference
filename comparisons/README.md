# Reference comparison

Statsmodels’ cov_hac computes the Bartlett/Newey–West sandwich for an intercept-only model fitted to the same sequence of rolling daily losses. The bandwidth, finite-sample convention and critical value match the registered native calculation.

[Measured comparison](results.csv) · [Implementation](benchmark.py) · [Coverage versus interval width](coverage-and-width.png)

## Result

On the archived EIA forecast example, both 95% endpoints agree to less than 0.000000001 for 1-, 7- and 28-day windows. In the separate seven-day, 90-observation simulation, IID coverage was 39.5% and working-AR coverage was 93.6%.

The new precision plot puts coverage and interval width on the same axes and shows Monte Carlo uncertainty. This distinguishes numerically correct HAC computation from adequate coverage at this effective sample size.

## Reproduce

The working-AR result is conditional on its dependence model. The repeated-trial table includes white noise, autoregressive and misspecified processes.

Install the reference environment with `python -m pip install -r comparisons/requirements.txt`. From the repository root, run `python -m comparisons.check`. The command recomputes every row of the public comparison.

[Upstream project](https://github.com/statsmodels/statsmodels) · [Upstream source snapshot inspected](https://github.com/statsmodels/statsmodels/tree/c16ae948c5e9ba662471aee18ca12bc56a7c9280)

### Inference without allocating every missing calendar day

Rebuild the [published results](sparse-calendar.csv) from the repository root.

```sh
python -m comparisons.sparse_calendar
```

For negative working correlations close to −1, the uncertainty of an average over even-length windows can be extremely small. Both calendar implementations now sum squared independent innovation weights. This preserves a positive variance when subtraction of covariances would round it below zero. The 100-day alternating-process regression test compares the result with an 80-digit covariance calculation. All 21 published electricity-data rows reproduce.
