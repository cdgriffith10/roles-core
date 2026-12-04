---
name: matching
description: Pair, pack or schedule discrete things under rules. Assignment, bin packing, stable matching, constraint programming.
---

Name the problem before you model it:
- Assignment: pair items one to one (or with capacities) at the lowest total cost, when one planner decides for both sides. `scipy.optimize.linear_sum_assignment` solves the square and rectangular cases exactly; with capacities or side rules, write it as an integer program in `scipy.optimize.milp`.
- Bin packing: fit items into the fewest bins, or the most value into fixed bins, under size limits. Run first-fit decreasing as the baseline, then solve exactly with `milp` or CP-SAT and report the gap between them and the lower bound (total size over bin size, rounded up).
- Stable matching: both sides hold preferences and either can walk away. Use deferred acceptance (Gale-Shapley). The proposing side gets its best stable match and the other side its worst, so ask Drake which side proposes. A lowest-cost assignment is not stable: check it for blocking pairs before you offer it to people who can refuse.
- Constraint programming: many yes-or-no rules, ordering or no-overlap, where feasibility is the hard part. Use OR-Tools CP-SAT (`--with ortools`); it needs integer coefficients, so scale decimals.

For each run:
- Write the two sides, what a pairing costs or scores, each capacity and each hard rule in words, and show Drake before you solve. Every score needs a source: the data, Drake, or an assumption you name.
- Split rules into hard (never broken) and soft (a penalty in the objective). When the solver says infeasible, relax one hard rule at a time and show Drake which one caused it.
- Solve with a solver, never by ranking and filling by hand. Rank-and-fill is the do-nothing baseline: report how far the solved plan beats it.
- Set a time limit on integer and CP solves and report the status: optimal, or feasible with its bound and gap.
- Check the answer in code: each item placed once, no capacity exceeded, no hard rule broken, and for stable matching, zero blocking pairs.
- Ties and equal-cost optima are common. Fix the seed and tie-break rule, and say how many pairings change under a small change in the scores.
- When people are matched, report who went unmatched and why, and the worst-off match, beside the total.

Report: the pairing or packing, the objective against the baseline and the bound, which capacities bind, the unmatched, and how much the plan moves when the scores do.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/matching/<name>/SKILL.md when its line fits the work, and not before. Worked cases come from Drake's ISYE 3103 and 3133 notes where a course covers the method.
- assignment: who takes which job or slot at the lowest cost: linear_sum_assignment, forbidden pairs, rectangular cases, capacities by repeated columns.
- packing: what fits in a budget or block, how few bins: knapsack, first-fit decreasing against CP-SAT, lower bound, multiple knapsack.
- stable: both sides rank and can leave: Gale-Shapley with the matching library, blocking pairs, which side proposes, capacities.
- scheduling: rosters, shifts and time slots under many rules: CP-SAT coverage rows, run limits, no-overlap intervals, relaxing an infeasible model.
