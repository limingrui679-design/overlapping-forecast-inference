# Is the evening revision worth changing an existing plan?

Across 184 delivery days from July to December 2025, switching from the 16:00 to the 22:00 forecast reduced mean daily absolute error from 2.451% to 2.351%. It also required moving an average of 0.943% of demand across half-hour plans, counting absolute changes. If changing one unit costs more than **0.106** times the penalty for missing one unit, always taking the later plan loses its advantage on this sample.

[Publication checks](README.md) · [Replay](decision.py) · [Results and interval sensitivities](decision.json)

## Decision before delivery

At 22:00 London time on the preceding day, a planner can see both editions. Let A and B be the load schedules selected by the [publication rule](replay.py) at 16:00 and 22:00. Change the full plan when the sum of absolute differences between B and A, divided by the sum of A, reaches a fixed threshold. The rule never sees realised demand. It takes no action on the 24 days with identical profiles.

The evaluation charges one unit per unit of absolute forecast miss and an additional c per unit changed. For each day the loss of revising, in percent, is

```text
100 × (sum |B − actual| + c × sum |B − A|) / sum actual
```

Keeping A incurs no change cost. All settlement periods have equal duration. The factor converting MW to half-hour energy cancels, including on clock-change days. The ratios describe modelled costs. They are not measured charges or cash savings.

## Freeze the rule before the second half

At midnight on June 30 in London, 179 delivery days had all their initial outturns published. The last training day was June 28. Minimise mean daily loss at each assumed cost over thresholds of 0%, 0.25%, 0.5%, 1%, 2%, 4% and never revising. Prefer the higher threshold on ties. Fix that choice before the first July forecast cutoff. We designed this retrospective sensitivity check after examining the annual archive.

| Relative cost c | Selected threshold | Changes | Keep 16:00 | Always take 22:00 | Selected rule |
|---:|---:|---:|---:|---:|---:|
| 0 | Any change | 160 | 2.451 | 2.351 | 2.351 |
| 0.10 | 1% | 69 | 2.451 | 2.445 | 2.408 |
| 0.25 | Never | 0 | 2.451 | 2.586 | 2.451 |
| 0.50 | Never | 0 | 2.451 | 2.822 | 2.451 |
| 1 | Never | 0 | 2.451 | 3.294 | 2.451 |

The middle scenario shows why a planner might set a threshold. At c = 0.10, acting on the larger revisions alone avoids 91 changes relative to updating on every difference. On overlapping seven-day means, the selected rule's difference from always updating has a working 95% interval of −0.064 to −0.006 percentage points. Against keeping the original plan, the interval reaches zero (−0.0820 to +0.0002). These are conditional working intervals at a Bartlett lag of 14 days. See lags 7 and 28 in the JSON. Daily and weekly estimates weight year-end dates differently.

**Independent bound.** For any observed load, the absolute-error improvement cannot exceed the amount the plan changed. At c ≥ 1, revising cannot lower the charged loss. The tests verify the bound day by day, as well as the threshold convention and time split.

Run `python -m gb_clock.decision --check` from the repository root after the [clock replay](README.md). The script cross-checks all component losses and publication times against the daily ledger.

Contains BMRS data © Elexon Limited copyright and database right 2024–2025. [BMRS licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/). The comparisons and cost assumptions are our own.
