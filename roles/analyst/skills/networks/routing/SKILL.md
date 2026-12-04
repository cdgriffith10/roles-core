---
name: networks-routing
description: Visiting many stops. TSP and capacity-limited VRP, nearest neighbor and 2-opt, OR-Tools routing with a time limit, and the gap to a minimum spanning tree bound.
---

Use this when Drake asks: in what order should we visit these stops? How many vehicles or visits do we need? How far is this route from the best one?

- One vehicle through every stop and back: TSP. Several routes from a depot with a load limit per route: VRP. Time windows, pickups and delivery, and a cap on route length are variants; each adds one constraint to the same model.
- Build the distance matrix first and say what it is: straight line, road distance or travel time. Use symmetric costs when travel is symmetric.
- Nearest neighbor builds a tour fast and often runs 15 to 25% above the best. Break ties by lowest index so the run repeats.
- 2-opt takes a tour and reverses a stretch of it whenever that shortens the tour; repeat until no reversal helps. Run it after nearest neighbor.
- OR-Tools routing (`pywrapcp.RoutingIndexManager`, `RoutingModel`) handles TSP, VRP, capacity, windows and distance caps. Distances must be integers, so scale (hundredths) and round. Set `search_parameters.time_limit.seconds` and a metaheuristic such as `GUIDED_LOCAL_SEARCH`.
- Capacity: `AddDimensionWithVehicleCapacity(demand_callback, 0, [cap]*vehicles, True, "cap")`. Total demand above vehicles × cap has no solution; check that first.
- Lower bound: a tour minus one link is a spanning tree, so `nx.minimum_spanning_tree(G).size(weight="weight")` is at most the best tour. The bound is loose; in the example below it sits 31% under the best route found. Report the gap, and write "best found", never "optimal", for a heuristic result.
- Exact solves (integer program with subtour cuts) work for a few dozen stops. Past that, use the heuristics and a time limit.
- Add a service time at each stop to the travel time before comparing routes; a short route with long stops can lose.
- Add fixed appointments as time windows in the model. Fixing their order by hand cuts off better routes.
- Check by code: every stop appears once, each route starts and ends at the depot, each route load is at or under capacity, and the total recomputes from the matrix.

Computed example:
- 12 stops and a depot at (50, 50) on a 100 by 100 grid, straight-line distance, seed 3. Nearest neighbor gives 313.1. 2-opt lowers it to 292.8. OR-Tools in 3 seconds gives 276.1. The minimum spanning tree bound is 191.3, so the gap is large and the bound alone cannot tell if 276.1 is near the best. With demands of 1 to 4 (total 35) and capacity 14, three routes loaded 12, 10 and 13 cost 337.6.

The same shape answers: the order of client visits for a consulting trip, how to batch field shoots for a social client across a city, in what order a posting tool should work through a long queue when each switch between platforms costs setup time.

Report: the route or routes with stop order, total distance or time and its unit, the bound and the gap, the method and its time limit, and the constraint check.
