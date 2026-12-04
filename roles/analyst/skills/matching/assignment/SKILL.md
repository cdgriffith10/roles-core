---
name: matching-assignment
description: One-to-one and capacity pairing at the lowest cost or highest score. scipy's linear_sum_assignment, forbidden pairs, rectangular cases and capacities.
---

Use this when Drake asks: who should take which job, client or slot to minimize cost or maximize score? What if some pairs are not allowed? What if one side can take several?

- Build the cost matrix first: rows are one side, columns the other, each cell a cost or a score with a named source. Print it for Drake.
- Call `scipy.optimize.linear_sum_assignment(cost)`. It returns `(rows, cols)`; the total is `cost[rows, cols].sum()`. For scores, pass `maximize=True` instead of negating.
- Rectangular matrices work: with 3 rows and 5 columns every row gets a column and 2 columns stay empty. Every row of the smaller side gets matched.
- Forbidden pair: put `np.inf` in the cell. If no full assignment avoids the infs, scipy raises `ValueError: cost matrix is infeasible`. That error is the feasibility answer; show Drake which rows or columns have too few allowed cells.
- Capacity k on a column: repeat that column k times in the matrix, then map the copies back to the original column.
- When pairs come with extra rules (a client can take at most 2 of one type, two workers cannot share a day), switch to `scipy.optimize.milp` with binary `x[i,j]`, row sums and column sums.
- Ties are common. Count the optimal pairings on a small case by brute force, or solve twice with a second objective, and tell Drake when the choice is arbitrary.
- Cost scale matters only in relative terms. Adding the same constant to a row or column changes the total and leaves the pairing alone.
- Compare to a rank-and-fill baseline: each row in turn takes its cheapest free column. Report the gap.
- Check in code: each row once, each column at most its capacity, no `inf` cell used.

Worked case (ISYE 3103, Assignment and Transportation Examples-June9, Assignment Example 1; times as printed): Alex takes 2 hours on any route, Bella 1.5 on Duluth and 2.5 on Midtown and Buckhead, Christos 3.5 on Duluth and 3 on the others.
- Computed: `linear_sum_assignment` gives Bella to Duluth, Christos to Buckhead or Midtown and Alex to the other: 6.5 hours. Two pairings tie at 6.5; the next best is 7.5.
- Example 2 (as printed): Alex knows every route, Bella only Duluth, Christos only Midtown and Buckhead. With inf in the barred cells scipy finds a feasible plan; if Alex also knew only Duluth it raises the infeasible error.

Computed example (rank-and-fill loses): costs [[1, 2], [1, 100]]. The first row takes the first column, leaving 100 for the second row, so rank-and-fill totals 101; the solver totals 3.

The same call pairs creators to client briefs, leads to account managers with a cap per manager, or consultants to projects.

Report: the matrix and its sources, the pairing, total against the baseline, any infeasible rule, and the number of tied optima.
