---
name: linear-programming-network
description: Flow problems on a graph. Transportation and transshipment, minimum-cost flow, shortest path and max flow with networkx.
---

Use this when Drake asks: how do I ship or route things from sources to sinks at the lowest cost? What is the cheapest path? How much can pass through, and where is the bottleneck?

- Draw the nodes and arcs first. Each arc gets a cost per unit and, if it applies, a capacity. Each node gets a supply (negative demand), a demand, or 0 for a pass-through.
- Minimum-cost flow: `nx.network_simplex(G)` returns `(cost, flow_dict)`. Set node attribute `demand` (supply is negative), arc attributes `weight` (unit cost) and `capacity`. Total demand over all nodes must sum to 0, or networkx raises an error.
- Supply above demand: add a dummy sink with cost 0 on arcs into it, and demand equal to the surplus. Supply below demand: add a dummy source, and read its flow as unmet demand.
- Shortest path is a minimum-cost flow of one unit. Use `nx.dijkstra_path` and `nx.dijkstra_path_length`. Dijkstra needs costs at or above 0; use `nx.bellman_ford_path` for negative costs, and it flags negative cycles.
- Max flow: `nx.maximum_flow(G, s, t)` and `nx.minimum_cut(G, s, t)`. The min cut is the bottleneck: the set of arcs whose capacities add up to the max flow. Name those arcs for Drake.
- With integer supplies, demands and capacities, the optimal flow comes out whole. Keep inputs integer: scale decimals first.
- A cheap direct arc is not always used. Two cheap hops through a hub can beat it, so keep the hub in the graph.
- Capacities create the interesting cases. Re-solve with a capacity on the busiest arc and report the cost increase.
- Check in code: flow in equals flow out at every pass-through node, each supply and demand is met, no arc exceeds its capacity.
- Ties are common. Say which equal-cost routes exist when Drake will act on one.

Worked case (ISYE 3133, Lecture 8b, socks transshipment; data as printed): warehouse 1 holds 2000 pairs, warehouse 2 holds 3000; customers need 1500, 1500 and 1000; a holding center sits between. Unit costs, warehouse 1 to holding, C1, C2, C3: 2, 4, 3, 5; warehouse 2: 3, 5, 2, 4; holding to C1, C2, C3: 1, 2, 2.
- The slide says the problem is balanced, yet supply is 5000 and demand 4000. Computed: I added a dummy sink for the 1000 surplus. `network_simplex` gives cost 11,500: 1500 pairs W1 to holding to C1, and W2 sends 1500 to C2 and 1000 to C3.
- Shortest path from warehouse 1 to C3 is through holding, cost 4 against 5 direct.
- Capping W2 to C2 at 1000 raises the cost to 12,000.

The same graph shape routes content through review steps, assigns leads to closers by capacity, or moves budget across channels with spending caps.

Report: the graph in words, the dummy node and why, the flow, total cost, the binding arcs, and the cost of each capacity change.
