---
name: networks-location
description: Where to put facilities. p-median, p-center and set covering as integer programs with scipy milp, the cost against number-opened curve, and fixed opening costs.
---

Use this when Drake asks: where should we open or place sites? How many do we need? What does one more site buy?

- Customers I with demand, candidate sites J, a distance for each pair. Say what distance means (road, time, or a zone match) and where demand comes from.
- p-median: open at most p sites, serve each customer from one open site, minimize total demand × distance. Variables x[i,j] (customer i served by j) and y[j] (site j open). Constraints: each customer served once, x[i,j] ≤ y[j], and sum of y at most p.
- p-center minimizes the worst distance instead. It protects the farthest customer and one remote customer can set the whole answer.
- Set covering: the fewest sites so every customer is within radius R. Constraint per customer: the sum of y over sites within R is at least 1. If no site is within R of someone, the model is infeasible; report who.
- Solve with `scipy.optimize.milp(c, constraints=LinearConstraint(A, lb, ub), integrality=np.ones(nv), bounds=Bounds(0, 1))`. Check `res.status` is 0 before reading `res.x`.
- Run the model for p = 1 to 6 and plot cost against p. The curve flattens; the elbow is where the extra site stops paying. Add the fixed cost of a site and the best p is where marginal saving equals it.
- With fixed opening costs and no limit on p (uncapacitated), add fixed cost × y to the objective and drop the sum-of-y limit. With site capacity, add demand served at j ≤ capacity × y[j].
- Set demand to volume (orders, followers, hours), or the sites follow customer counts.
- Candidate sites and customer points are guesses. Re-solve with a different customer sample or a demand shift of 20% and see whether the open set changes.
- The models answer different promises: p-median serves the average customer, p-center the worst off, covering a stated radius. Pick the one that matches what Drake promises.
- Check by code: each customer assigned once, to an open site, no site above capacity, and the objective recomputes from the assignment.

Computed example:
- 14 customers with demands 1 to 9 and 6 candidate sites on a 100 by 100 grid, straight-line distance, seed 5. Total weighted distance by number of sites opened: 1 site 2,935.5; 2 sites 2,035.7; 3 sites 1,611.1; 4 sites 1,391.6; 5 sites 1,262.8. Each added site saves less (900, 424, 220, 129). Set covering: radius 30 is infeasible, radius 40 and 50 need 4 sites, radius 70 needs 2.

The same shape answers: where to hold in-person events for a client's audience, which regions to run local ad pushes in, which time slots or channels (as sites) cover the most of a client's audience.

Report: the open sites and each customer's assignment, cost for each p with the elbow, the fixed cost assumed, the customers farthest from their site, and how the open set moves under a demand shift.
