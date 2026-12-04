---
name: linear-programming-sensitivity
description: Shadow prices, reduced costs and how far each input can move before the plan changes. Reads the duals from scipy's HiGHS solver and checks them by re-solving.
---

Use this when Drake asks: what is one more hour, dollar or slot worth? How far can the budget or a price move before the plan changes? Which constraint should I loosen first?

- A shadow price is the change in the objective per extra unit of one right-hand side. It holds only inside a range. Past the range the binding set changes and the price jumps.
- In `scipy.optimize.linprog(..., method="highs")` read `res.ineqlin.marginals` (one per `<=` row), `res.eqlin.marginals`, and `res.lower.marginals` (reduced costs of the variables). HiGHS always minimizes, so for a max problem you pass `-c` and flip the sign of every marginal: shadow price = `-marginal`.
- Slack is `res.ineqlin.residual`. A row with slack above 0 has shadow price 0. Extra supply of a resource you already have left over is worth nothing.
- A reduced cost says how much a variable's profit must rise before the plan uses it. A variable at 0 with reduced cost r needs profit gain of r to enter.
- scipy gives no ranging output. Get the range by re-solving the model over a grid of right-hand sides and watching where the marginals change. State the grid.
- Verify every shadow price once: add 1 to the right-hand side, re-solve, and compare the objective change. A mismatch means the step crossed a range edge or the model is degenerate.
- Degenerate plans (a basic variable at 0) give ties between duals. Different solvers print different valid prices. Say so and quote the range of the prices.
- A zero range, such as a cost that sits on a tie, means two plans are as good as each other. Report both and let Drake choose.
- Quote the shadow price with its units and range: "$1 per finishing hour for 80 to 120 hours". Compare it to the market price of buying that unit. Buy while the market price stays below it.
- Sensitivity covers one input at a time. For two inputs moving together, re-solve.
- The price is exact only for a linear model. An integer model has no shadow prices; re-solve with the changed input.

Worked case (ISYE 3133, Lecture 21, as printed): max 3x1 + 2x2 with 2x1 + x2 <= 100 (finishing hours), x1 + x2 <= 80, x1 <= 40. The lecture's optimum is x1 = 20, x2 = 60, objective 180.
- `linprog` returns the same plan (computed). Shadow prices are 1, 1 and 0. The third row has 20 of slack.
- Re-solving with 101 finishing hours gives 181, so one hour is worth 1. The price holds for 80 to 120 hours; at 121 hours the objective stays 200 and the price drops to 0.
- Row 2 holds its price of 1 from 60 to 100. The profit of x1 can move from 2 to 4 before the plan changes: at 1.9 the plan is (0, 80), at 4.1 it is (40, 20).

The same method prices an extra ad-budget dollar, an extra posting slot per week, or an extra consultant hour, and tells a firm when buying more stops paying.

Report: the plan, the binding rows, each shadow price with units and range, the check by re-solve, and any tie.
