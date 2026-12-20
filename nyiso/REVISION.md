# Should New York adopt a British rule for revising load plans?

**The British rule changed 198 fewer daily plans than full revision.** It also
missed slightly more demand in absolute terms. Whether the trade pays depends
on what it costs to change a plan. On 297 complete seven-day windows in
January–November 2026, the British rule had the lowest average loss among the
six policies at the assumed price of 0.10. The adjusted comparison with full
revision remained uncertain at all three correlation bandwidths.

[Hourly test data](heldout.csv.gz) · [24 source archives](heldout_sources.json) ·
[All 15 contrasts and cost ranges](revision.json) · [Computation](revision.py) ·
[Independent checks](../tests/test_revision.py)

## How much of the revision should a planner use?

Let A be yesterday's file for the same delivery hours as today's new forecast B.
Action x moves every hour of the plan from A toward B by the same fraction.
A gate chooses zero or one using the absolute volume of the revision divided by
the volume of A. The planner can calculate both quantities before seeing demand Y.
For a cost of c per unit moved relative to one per unit of error, score each day by

```text
plan = A + x (B − A)
loss = 100 × (sum |plan − Y| + c × sum |plan − A|) / sum Y
```

Take the mean within each complete seven-day window, then give every window
the same weight. A day enters up to seven times. The table counts changed
days once each. One day had two identical forecasts. The movement column is
a share of demand. Its contribution to loss is one tenth of that number.

| Policy frozen before the test | Days changed / 327 | Error (%) | Movement (%) | Loss at c = 0.10 (%) |
|---|---:|---:|---:|---:|
| Keep A | 0 | 2.9195 | 0.0000 | 2.9195 |
| Move halfway | 326 | 2.7424 | 0.5171 | 2.7941 |
| Adopt B | 326 | 2.6731 | 1.0342 | 2.7765 |
| Fit a fraction in New York | 326 | 2.6731 | 1.0342 | 2.7765 |
| New York gate at 0.25% | 315 | 2.6722 | 1.0268 | 2.7749 |
| British gate at 1% | 128 | 2.6890 | 0.6893 | 2.7579 |

### What was known at the decision date?

- **Britain.** Refit the [original gate](../gb_clock/DECISION.md) on 179 days
  ending June 28, 2025. Its 1% threshold came from 16:00 and 22:00 British
  editions. Transfer just that threshold. New York uses hourly loads and
  consecutive daily files. The British half-hours never enter New York scores.
- **New York.** Fit using 356 eligible days in 2025 with load clocks before
  December 29 at 00:00 local time. The last training day was December 27.
  The first earlier forecast in the test is dated December 30 at 07:15:02.
  Minimise loss on the 332 complete training windows over the same gates
  as Britain (0%, 0.25%, 0.5%, 1%, 2%, 4% and never). Ties favour the
  higher gate. This selects 0.25%. British training used equal daily weights.
- **Continuous alternative.** If the revision is nonzero in an hour, the
  absolute error has a kink at (Y − A) / (B − A). Weight each kink by
  |B − A| times its day's window count divided by the day's total load.
  Clip kink locations to [0, 1], which preserves their slopes inside this
  interval. Put additional mass c times the total weight at zero to charge
  for changes. The lower weighted median minimises the convex loss. Here it
  was **1.0**, the same action as full revision. An independent calculation
  of the left derivative at one confirms the boundary optimum.
- **Test.** Use the 11 complete months of 2026 available for this replay.
  The [NYISO forecast](https://mis.nyiso.com/public/csv/isolf/20261101isolf_csv.zip)
  and [integrated load](https://mis.nyiso.com/public/csv/palIntegrated/20261101palIntegrated_csv.zip)
  archives supply 8,016 hours across all 334 delivery days. December 2025
  bridges the first previous file and the 168-hour clock check. Its two
  hashes must match the [original lock](sources.json). The comparison uses
  historical archive timestamps. This is a retrospective test of decision
  timing, with no claim of live operation or preregistration.

## How much uncertainty remains?

Use the [original archive screen](README.md#how-much-does-timing-matter).
A late forecast file affects both its first and second delivery days. This
excludes March 12–13, July 18–19 and October 12–13. A late prior-week
load file excludes May 8. Retaining the original week check keeps the
eligibility rule comparable even though this experiment prices two file
editions. Closing these gaps would create 24 extra windows.

Subtract each baseline's loss from the British gate's loss on the same
windows. Compute a Bartlett covariance on centred weekly differences at
their actual calendar starts. The variance sums all ordered residual
products at separation h with weight max(0, 1 − |h| / (L + 1)), divided
by the squared number of windows. The working normal bands use a two-sided
Bonferroni correction over all 15 policy pairs and lags L of 7, 14 and
28 days, including the duplicate fitted action. The critical value is
3.2608. The archive supplies one path, and these approximate bands
condition on the fitted policies and the observed calendar.

| British gate minus | Mean difference (pp) | Adjusted 95% working band at lag 14 (pp) |
|---|---:|---:|
| Full revision | −0.0186 | [−0.0666, +0.0294] |
| Local gate | −0.0170 | [−0.0659, +0.0319] |
| Keep A | −0.1616 | [−0.3108, −0.0125] |

Against keeping A, the upper endpoint rose to **+0.0066** at lag 28.
Against full revision, the mean stayed negative after removing all windows
touching each month in turn (−0.0248 to −0.0129 pp). This deletion check
describes sensitivity to individual months.

Requiring more than 16 hours of clearance leaves 282 eligible days. Only
194 of them enter a complete window, leaving 98 windows. British and full
revision losses become 2.9744% and 2.9974%. The stricter rule changes the
sample and cannot identify the causal effect of earlier availability.

## What would change the decision?

Keep the six actions fixed and vary the charge applied during scoring.
Each policy gives a line with its mean absolute error as intercept and its
mean movement as slope. Intersect its pairwise inequalities against all
other lines to find where it achieves the lowest recorded loss.

| Relative price per unit changed | Lowest historical loss |
|---|---|
| 0 to 0.04968 | New York gate |
| 0.04968 to 0.31028 | British gate |
| 0.31028 to 0.34252 | Move halfway |
| Above 0.34252 | Keep A |

Adjacent policies tie at the exact cutoffs. These are descriptive
breakpoints from the later sample. Selecting a price or refitting a rule
after viewing them would require a fresh test. The linear charge represents
a planning assumption. Actual implementation costs were unavailable.

## Reproduce

After installing the [project dependencies](../requirements.txt), run the
first two commands offline. The third downloads or reuses the 24 locked
archives and checks the projected CSV byte for byte before compression.
If the Python HTTP retries exhaust after a broken transfer, the downloader
can retry the same HTTPS endpoint with an installed curl. Both clients must
meet the pinned digest before the archive enters the cache.

```sh
python -m nyiso.revision --check
python -m unittest discover -s tests -p test_revision.py
python -m nyiso.extend .cache/nyiso --fetch --check
```

The tests reconstruct eligibility from UTC timestamps, independently roll
a complete daily index, compare dense covariance matrices to the lag sums,
check the optimizer against every kink on small profiles, and probe 1,001
prices. The [source parser](build.py) checks the 11 zones and the 23- and
25-hour clock changes. Only NYISO records enter the 2026 ledger.

Contains BMRS data © Elexon Limited copyright and database right 2024–2025.
[BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/).
