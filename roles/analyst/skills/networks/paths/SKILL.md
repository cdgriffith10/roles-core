---
name: networks-paths
description: Cheapest or fastest way through a graph. Dijkstra, Bellman-Ford and negative cycles, all-pairs distances, minimum spanning tree, and the critical path of a task chain.
---

Use this when Drake asks: what is the cheapest route from A to B? Which task chain sets the finish date? What is the cheapest way to connect everything?

- Dijkstra needs every link cost at or above zero: `nx.dijkstra_path(G, s, t)` and `nx.dijkstra_path_length`. Use Bellman-Ford (`nx.bellman_ford_path`) when any cost is negative, such as a credit or a refund.
- A cycle with negative total cost makes the shortest path unbounded. Test first with `nx.negative_edge_cycle(G)`. If it returns True, fix the data; no path answer exists.
- Distances between all pairs: `dict(nx.all_pairs_dijkstra_path_length(G))` for sparse graphs, `nx.floyd_warshall(G)` for dense ones up to a few hundred nodes. Past that, `scipy.sparse.csgraph.dijkstra` on a sparse matrix.
- Costs on nodes (a handoff takes time) move onto the links leaving the node, or the answer drops the first or last step.
- A zero cost link in a sparse matrix vanishes in scipy. Use a tiny positive cost or the networkx call.
- Critical path: nodes are tasks, links are "must finish before", link weight is the duration of the task it leaves. `nx.dag_longest_path(W, weight="w")` gives the chain that sets the finish. The graph must have no cycles; check `nx.is_directed_acyclic_graph(W)`.
- Slack on a task off the critical path is the delay it can take before the finish moves. Shorten a task on the critical path and the finish moves up to the slack of the next chain.
- Minimum spanning tree: the cheapest set of links that joins every node, `nx.minimum_spanning_tree(U)`. It has n − 1 links and no start or end. It is a lower bound on any tour (see the routing sub-skill), and a way to read which links hold a network together.
- Many starts, one target: reverse the links with `G.reverse()` and run one `nx.single_source_dijkstra_path_length` from the target, instead of one search per start.
- Ties give several equal answers. Report the one you chose and how many ties exist if it matters.
- Check by code: the path starts at s, ends at t, every link exists, and its summed cost equals the reported length.

Worked case (computed example):
- links s-a 4, s-b 2, b-a 1, a-c 5, b-c 8, c-t 3, a-t 10, directed as written. The cheapest s to t path is s, b, a, c, t at cost 11. Setting a-c to −2 gives cost 4 by Bellman-Ford, and adding c-b at −1 creates the cycle b, a, c, b of cost −2, so `negative_edge_cycle` returns True. Critical path: brief 2, copy 3, design 4, review 1, schedule 1 days, with review after both copy and design: brief, design, review, schedule, 8 days; copy has 1 day of slack.

The same shape answers: the fewest handoffs from a lead to a closed client, the task chain that sets a campaign launch date, the cheapest set of links to keep every account in a referral network connected.

Report: the path or tree with its cost, which cost rule you used (Dijkstra or Bellman-Ford) and why, the critical chain with slack on the others, and the links whose cost change would reroute the answer.
