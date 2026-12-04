---
name: matching-packing
description: Fitting items into limited space or time. Knapsack, bin packing, first-fit decreasing and exact solves with scipy milp and OR-Tools CP-SAT.
---

Use this when Drake asks: which items fit in one budget, block or slot for the most value? How few bins, days or sessions hold everything? How far is a quick packing from the best one?

- One container, pick items for value: knapsack. Solve with `scipy.optimize.milp`, `integrality` 1 on every item variable, one `<=` row for the capacity. Use bounds 0 to 1 for pick-or-skip, and 0 to infinity for repeatable items.
- Many containers, fewest used: bin packing. Lower bound is `ceil(sum(sizes) / capacity)`. No plan can beat it.
- Baseline: first-fit decreasing. Sort sizes high to low, put each item in the first bin it fits, open a new bin when none does. It is a fast baseline and can lose a bin to the optimum.
- Exact: CP-SAT. Binary `x[i,b]` for item in bin, `AddExactlyOne` per item, `Add(sum(size_i * x[i][b]) <= cap * y[b])`, `Minimize(sum(y))`. Set `max_time_in_seconds` and read `StatusName`, `ObjectiveValue` and `BestObjectiveBound`.
- Stop when the plan equals the lower bound. That proves it optimal and saves the solve.
- Fixed bins, most value: add a value per item, let items stay unplaced (`AddAtMostOne`), and maximize value placed. This is the multiple knapsack.
- Several limits per item (minutes and budget, size and weight): one capacity row per limit. First-fit needs a rule for ordering, so skip it and go straight to the exact model.
- Item sizes must be integers in CP-SAT. Scale minutes or cents to whole numbers first.
- Symmetry slows the search: bins are interchangeable. Cap the bin count at the first-fit answer instead of one bin per item.
- Check in code: every item placed once, each bin load at most capacity, count of bins equals the reported objective.

Worked case (ISYE 3133, Lecture 19, integer knapsack; data as printed): max 12x1 + 4x2 + 5x3 subject to 5x1 + 2x2 + 3x3 <= 13, integers at or above 0.
- Computed: `milp` returns x = (2, 0, 1), value 29. The LP relaxation returns (2.6, 0, 0), value 31.2, so integrality costs 2.2.

Computed example (first-fit decreasing loses a bin): task lengths in minutes 49, 45, 36, 34, 32, 26, 26, 25, 21 into 100-minute blocks. The lower bound is ceil(294 / 100) = 3. First-fit decreasing opens 4 blocks. CP-SAT proves 3 optimal in under a second.

The same packing schedules posts into a daily slot budget, batches client reports into review hours, or fits tasks into consultants' weekly hours.

Report: the capacity and sizes with sources, the first-fit result, the exact result with its status and bound, the lower bound, and what stays unplaced.
