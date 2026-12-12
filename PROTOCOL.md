# Registered comparison

Use the six EIA-930 balancing authorities CISO, ERCO, ISNE, MISO, NYIS and PJM. Score the published day-ahead forecast and last week's observed demand at identical UTC hours. Negative paired loss differences favour the reported forecast. Separate 2020–2022 calibration from 2023–2024 evaluation. Require 24 matched hours and preserve calendar continuity. Screen inputs above two million MW in the primary panel; retain an unscreened sensitivity. Retain coverage by date.

Compare naive overlapping, nonoverlapping t, Bartlett HAC, circular block bootstrap applied **before** rebuilding the overlap, and a working AR(1) interval using primitive-day weights. In simulations add a known-covariance reference. Vary 90/365 primitive observations and 1/7/28-day windows. Use 1,000 replications with a common path across widths, 399 bootstrap draws, and seeded Gaussian white noise, observed-calibration AR(1), strong AR(1), MA(1), and heavy-tailed AR(1) processes. Report coverage with Wilson intervals, interval width, bias and Monte Carlo standard error.

Use held-out calendar paths and block length originally determined from the number of primitive observations. Examine the consequences of overlapping observations independently of serial dependence in the underlying daily process. The working AR(1) correlation is set from calibration before the evaluation period. Distinguish real historical loss comparisons from known-truth simulation.

## Prospective four-week block check

Anchor disjoint 28-day windows on January 1 of each year. Follow the original peak screen and retain a block when all regions are present on at least 24 of its 28 days. Freeze the 2020–22 block means and daily distribution before opening 2023–24 outcomes. Compare the 80% empirical block range (finite-sample outward ranks) with a normal range based on the standard error of independent days and a range from an AR(1) daily covariance, using the same training daily mean for the latter two. Evaluate prospective prediction of observed block averages with coverage, width and interval score. The test and training periods span different energy conditions.
