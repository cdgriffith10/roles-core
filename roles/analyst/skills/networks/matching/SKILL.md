---
name: networks-matching
description: Matching on a graph. Whether everyone can be placed (bipartite maximum matching), who blocks a full placement, and best-scoring pairs drawn from one pool.
---

Use this when Drake asks: can everyone be placed at all? Who is blocking a full placement? Which pairs inside one group score best together?

For two sets with a cost or score on every pair (who takes which job at the lowest total), read the matching skill's assignment sub-skill. This sub-skill covers the cases where the graph itself is the question.

- Feasibility alone (can everyone be placed?): build a bipartite graph with a link where a pair is allowed and run `nx.algorithms.bipartite.maximum_matching(B, top_nodes=rows)`. It returns each pair in both directions, so its size is `len(m) // 2`. The matching is complete when that size equals the smaller side.
- When it falls short, name the blockers: a group of rows whose allowed columns, taken together, number fewer than the group. Show Drake that group; adding one allowed pair there is the fix.
- One pool, pairs within it (mentor and mentee from one list, partners drawn from one group): `nx.max_weight_matching(G)` on a general graph, with scores as link weight. Pass `maxcardinality=True` when leaving nobody out matters more than the total score.
- Scores need a common scale. Standardize each data point before adding them into one fit score, and state the weights.
- Capacity above one (a worker takes three jobs) is a flow problem: read the flows sub-skill.
- Preferences with no scores, where each side ranks the other and pairs must hold against swaps: read the matching skill's stable sub-skill.
- Check by code: each node appears in at most one pair, and every chosen pair is a link in the graph.

Worked case (ISYE 3103, Assignment and Transportation Examples-June9.pdf, Assignment Example 2, as printed: Alex any route, Bella Duluth alone, Christos Midtown and Buckhead):
- The maximum matching has size 3, for example Bella Duluth, Christos Midtown, Alex Buckhead, so a full placement exists. Computed.
- Computed variation: if Alex also knew Duluth alone, Alex and Bella would share one allowed route, the matching drops to size 2, and that pair is the blocker.

The same shape answers: can every client get a manager who knows their platform, which two members of a platform to introduce by fit score, which creators to pair for a joint post.

Report: whether a full placement exists, the pairs, the blocking group when it does not, and the score weights.
