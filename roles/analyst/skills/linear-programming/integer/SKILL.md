---
name: linear-programming-integer
description: Whole-unit and yes-or-no decisions. Integer and binary variables, fixed charges, if-then rules and big-M constraints, solved with scipy's milp.
---

Use this when Drake asks: can I only choose whole units or yes/no? What if opening a channel costs a setup fee? If I pick A, must I also pick B? Why does rounding the LP answer fail?

- Use an integer program when any decision is yes/no. Whole counts that run into the hundreds can stay continuous, then round and check feasibility. Small counts need integers.
- Call `scipy.optimize.milp(c, constraints=LinearConstraint(A, -np.inf, ub), integrality=ints, bounds=Bounds(lo, hi), options={"time_limit": 30})`. `integrality` is 1 for integer and binary variables, 0 for continuous. Bound a binary at 0 and 1 in `Bounds`. `milp` minimizes, so negate `c` for a max.
- Fixed charge: `x <= M*y`, `y` binary, cost `f*y` in the objective. If `y = 0`, `x` must be 0.
- If A then B: `yA <= yB`. At most k of n: `sum(y) <= k`. Exactly one: `sum(y) == 1`. Either-or on two rules: relax one with `M*(1-z)` and the other with `M*z`.
- Set M to the smallest value the data allows: the largest `x` that resources permit. A huge M (1e4 instead of 40) weakens the LP bound and slows the search; a too-small M cuts off good plans.
- Rounding the LP answer can break a constraint or land far from the best integer plan. Round down for a feasible plan and measure the loss against the true optimum.
- The LP relaxation value bounds the integer optimum from above for a max problem. The gap between the two shows how much integrality costs.
- After the solve, check `res.status` (0 is optimal; 1 means the time limit hit, so read `res.mip_gap`), then verify integrality and every row in code.
- Integer models have no shadow prices. To value one more unit, re-solve.
- Tie-break equal optima by a second solve that fixes the first objective and minimizes the number of open options.

Worked case 1 (ISYE 3133, Lecture 6, fixed cost; data as printed): shirts, shorts, pants earn $6, $4, $7 per unit; labor use 3, 2, 6 hours of 150; cloth use 4, 3, 4 sq yd of 160; machine rent $200, $150, $100 per week.
- Computed: `milp` with M = 40, 53, 25 (each product's resource limit) returns pants only, 25 units, rent $100, profit $75. The LP relaxation bound is 81.1; with M = 10,000 it is 249.3, a useless bound. Both give 75 as the integer answer.

Worked case 2 (ISYE 3133, Lecture 6, desks and chairs; data as printed): max 40x1 + 25x2, x2 >= 2x1, 4x1 + 3x2 <= 20, 5x1 + 4x2 <= 24.
- Computed: the LP optimum is (1.85, 3.69) worth 166.15. Rounding down to (1, 3) earns 115. The integer optimum is (0, 6) worth 150, 30% above the rounded plan.

The same model decides which of several clients to onboard when each needs a setup block, which posting formats to keep when each carries a tool fee, or which analysts to staff on a fixed-price job.

Report: the model in words, M and how you set it, status and gap, plan, the LP bound, and the loss from rounding.
