# Predict the next 28-day average

[Compare prediction bands](https://limingrui679-design.github.io/overlapping-forecast-inference/blocks.html) · [All observed block outcomes and predictions](../showcase/block-prediction.json) · [Rebuild](block_prediction.py)

Average the screened daily difference in absolute errors across all six balancing authorities and express it as percentage points of load. Start disjoint 28-day blocks on January 1 of each year; omit leftover year-end days. Keep a block with at least 24 aligned observed days. Thirty-four eligible 2020–22 blocks fit the empirical reference range. All three predictive bands are frozen from the earlier period. The normal comparisons assume 28 planned days and use training daily mean and variance, with either independence or lag-one correlation estimated from genuinely adjacent training calendar dates. The empirical interval uses the third smallest and third largest of the 34 block averages. The test outcome is the observed mean over eligible days.

Across 22 later eligible blocks, the independent-day 80% band covered seven while the training AR(1) and empirical bands covered sixteen each. The empirical band was wider than the AR(1) band (5.42 versus 4.83 points) and had lower interval score (6.96 versus 7.45). Split the observed records by year in the explorer. These results check prediction of a future block average. They do not measure repeated-sampling coverage of a confidence interval for an unknown population mean.

Run `python -m comparisons.block_prediction --check` to reproduce the full block ledger.
