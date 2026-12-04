---
name: linear-programming-piecewise
description: Shrinking or growing returns inside a linear program. Piecewise-linear profit or cost, solved as a plain LP when the curve bends the right way and with binaries when it does not.
---

Use this when Drake asks: what if the 10th post earns less than the first? What if a vendor gives a volume discount? What if a bonus starts after a threshold? The parent skill says to model shrinking returns in pieces; this is how.

- Cut the curve into segments with a slope for each, and a breakpoint where the slope changes. Check each slope against the data before you build anything.
- Max profit with a concave curve (slopes fall as x grows), or min cost with a convex curve (slopes rise): the plain LP works. Add a variable `z` for the curve's value, maximize `z`, and add one constraint `z <= slope_i * x + intercept_i` per segment. The solver sits on the lowest line, which is the curve.
- The reverse shapes (rising returns for a max, falling unit costs for a min) need binaries: one `x_i` per segment capped at the segment width, plus a binary per later segment so it opens only after the earlier one is full (`x_i >= width_i * w_i`, `x_{i+1} <= width_{i+1} * w_i`). Solve with `milp`.
- Test the shape in code: take the slopes in order and compare. For a max problem every slope must be at or below the one before.
- The min-of-lines trick on a curve that bends the wrong way gives a plan that is too low. A plain LP on segments of a wrong-way curve fills the steepest segment first and overstates profit. Neither warns you.
- Keep the intercepts right. Line `i` is `value_at_breakpoint + slope_i * (x - breakpoint)`, so the lines meet at the breakpoints. Print `z` against the curve at the solution to confirm they match.
- Use one slope for all x only when you can show the average slope is close to the marginal slope at the optimum.
- Counts: the solution may land between whole units. Make `x` integer if units are whole.
- More segments fit a smooth curve better and cost little in an LP. Four to six fit most curves.
- Re-check the final plan against the true curve; the LP reports `z`, and you should recompute the profit from the original function.

Worked case (ISYE 3133, Lecture 20, Furnco; data as printed): max p(x) + 15y, y >= 2x, 4x + 3y <= 200. Desks earn $30 each for the first 10, $10 each for the next 20 (the slide's text says 15 in one place; its model and breakpoints use 20), $2.50 each after 30.
- Computed: the `z <= li(x)` LP gives x = 10 desks, y = 53.33 chairs, profit 1100. Pricing every desk at $30 plans 20 desks and claims 1200, but the real profit of that plan is 1000.

Computed example (wrong-way curve): same constraints, desks earn $5 each for the first 10 and $40 each after. The LP on segments skips the first segment and claims 1400. `milp` with a binary for the second segment gives x = 20 desks (10 plus 10), y = 40 chairs, profit 1050. The min-of-lines trick returns 850.

The same shapes cover ad spend that saturates, a volume discount on a posting tool's seats, or a retainer with tiered rates.

Report: the segments and slopes, the shape test, the model type used, the plan, the profit recomputed on the true curve.
