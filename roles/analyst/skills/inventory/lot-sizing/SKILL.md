---
name: inventory-lot-sizing
description: Demand known by period. Wagner-Whitin dynamic lot sizing as a shortest path, Silver-Meal, lot-for-lot, and parts demand from a parent's schedule (requirements explosion).
---

Use this when Drake asks: in which weeks should we place orders, and for how many? What does each order cover? When must the parts arrive for this build schedule?

- Applies when demand per period d_t is known or forecast, each order costs K, and holding costs h per unit per period. Steady demand over a long horizon belongs to EOQ.
- Cost of one order in period i covering periods i to j − 1: K + h·sum over t of (t − i)·d_t. Order in period i for whole periods of future demand.
- Wagner-Whitin: put nodes 0 to T on a graph, an arc i to j for each such order, and find the cheapest path from 0 to T. Use `networkx.shortest_path(G, 0, T, weight="weight")`. A dynamic program over the same arcs gives the same cost.
- Without capacity, an optimal plan orders when stock is zero. With order caps or a production limit this fails; write an integer program (`scipy.optimize.milp`).
- Silver-Meal grows the cover while cost per period falls and stops at the first rise. It is a fast rule and sometimes misses the optimum by a few percent; run it against Wagner-Whitin.
- Lot-for-lot (order each period's demand) costs K·T and is the baseline for high h or low K. One order for everything is the other extreme.
- Requirements explosion: a part's need in period t − lead time = units per parent × the parent's order release in period t. Forecasting the part from its own history double counts the parent's batching.
- Add sub-assemblies level by level from the finished item down; a part used by two parents sums both needs in each period.
- Check the plan in code: stock never goes negative, ending stock is zero (or the stated target), and the plan's cost equals the path cost.
- The result is sensitive to the last periods. A rolling horizon with a forecast beyond T changes the final order; test with two extra periods.
- In a rolling plan, freeze the near periods and replan the rest each period with fresh demand.

Worked case (computed example):
- d = [10, 20, 50, 40, 30, 10], K = $100, h = $1 per unit per period. Wagner-Whitin orders in period 1 for periods 1 to 2 and in period 3 for periods 3 to 6, cost $350. Lot-for-lot costs $600, one order for all six periods $510, Silver-Meal $350. Explosion: a parent releases [0, 100, 0, 80, 120] with 2 parts each and a 1-week lead; the part is released [200, 0, 160, 240, 0].

The same shape answers: which weeks to buy a client's ad block when the budget has a fixed signup fee, when to buy content batches from a freelancer, when to renew licences against a hiring plan.

Report: the order periods and quantities, total cost against lot-for-lot and the current rule, the K and h used with their source, and the cost change if the horizon grows by two periods.
