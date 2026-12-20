# Reproduction and verification

| Check | Evidence |
|---|---|
| Forecast and baseline use the same hours | Ten hashed official sources and exact prior-week joins |
| Measurement scale and calibration | Daily paired losses, calendar adjacency and a dated training cutoff |
| Estimator implementation | Primitive weights compared with explicit rolling windows |
| Finite covariance | Linear recurrence compared with dense Toeplitz covariance |
| Robust interval | Bartlett sandwich checked against an independently constructed weight matrix |
| Calendar gaps | Window counts checked against a complete pandas date index |
| [2026 rule transfer](nyiso/REVISION.md) | Independent local-date filters, weighted loss derivative, 45 dense covariance checks and 1,001 cost comparisons in the [transfer tests](tests/test_revision.py) |
| Bootstrap | Primitive resamples checked against explicit reconstructed windows, with location invariance |
| Coverage uncertainty | Seeded experiments, Wilson bounds, MC standard error, widths and bias |
| Edge cases | Constant shifts, invalid inputs, missing dates and unscreened sensitivity |
| Reproducibility | Two Python versions plus independent reconstruction of every reported numeric result from the paired daily extract |

The known-covariance reference uses an exact Gaussian quantile under Gaussian data. In the heavy-tailed scenario the covariance is known and the Gaussian interval is an approximation. The missing-calendar simulation conditions on the actual availability pattern. The empirical interval describes the recorded periods and regions. [Verification code](tools/check.py) · [Independent numerical tests](tests/test_inference.py)
