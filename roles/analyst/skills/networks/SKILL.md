---
name: networks
description: Things joined by links: shortest path, max flow, min-cost flow, transportation, routing (TSP, VRP), facility location, and who is central or clustered in a graph.
---

A network is any set of things joined by links: roads and stops, but also steps and handoffs, accounts and follows, pages and links, people and referrals. Build the graph first: what a node is, what a link is, whether links have direction, and what each link carries (cost, time, capacity, weight). Show Drake before you solve.

- Read the graph before modeling: node and link counts, connected pieces, degree spread. A few hubs, or pieces that don't connect, change which method fits.
- Shortest path: Dijkstra for non-negative costs, Bellman-Ford when costs can be negative. For every pair, run it from each node.
- Max flow: the most that moves from source to sink under link capacities. The min cut is the bottleneck set of links; report it, since widening any other link gains nothing.
- Min-cost flow covers transportation, transshipment and assignment: supply at some nodes, demand at others, a cost and capacity per link. With whole-number supplies and capacities the solution comes out whole. Check that supply meets demand, and add a dummy node for the gap.
- Routing: one tour through every stop (TSP), or several capacity-limited routes from a depot (VRP), with time windows or pickups as variants. Exact solves stop scaling at a few dozen stops. Build a route with nearest neighbor or savings, improve it with 2-opt, or use OR-Tools routing (`--with ortools`) under a time limit. Report the gap to a lower bound such as the minimum spanning tree, never "optimal" from a heuristic.
- Facility location: which sites to open and who each serves. p-median cuts total distance, p-center the worst distance, set covering the number of sites that reach everyone within a limit. Write it as an integer program, and plot cost against the number opened: the curve flattens.
- Describing a graph: degree for reach, betweenness for brokers between groups, PageRank for standing passed along links, community detection for groups denser inside than out. Centrality and communities describe; they don't show influence. Read the causal-inference skill before claiming a link spreads behavior.
- Use `networkx` (`--with networkx`) for paths, flows and measures, `scipy.sparse.csgraph` when the graph is large, `scipy.optimize.milp` for location models.
- Distances and travel times need a source. Straight-line distance understates road distance; say which you used.
- Check the answer in code: flow conserved at every node, no capacity exceeded, every stop visited once, every customer assigned to an open site.

Report: the path, flow, routes or sites; the objective against the current plan and against the bound; which links or capacities bind; and how the plan moves when the costs do.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/networks/<name>/SKILL.md when its line fits the work, and not before.
- paths: cheapest or fastest way through a graph, what sets a finish date: Dijkstra, Bellman-Ford, negative cycles, all-pairs, spanning tree, critical path.
- flows: how much can move and at what cost: max flow and min cut, transportation, transshipment, dummy nodes, flow checks.
- matching: whether everyone can be placed (bipartite maximum matching), who blocks it, best-scoring pairs in one pool. Cost-matrix assignment lives in the matching skill.
- routing: visiting many stops: TSP, VRP, nearest neighbor, 2-opt, OR-Tools with a time limit, the gap to a bound.
- location: where to put sites: p-median, p-center, set covering as integer programs, cost against number opened.
- centrality: who matters in a graph of people or accounts: degree, betweenness, PageRank, components, communities.
