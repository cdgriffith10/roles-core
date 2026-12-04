---
name: networks-centrality
description: Describing who matters in a graph of people or accounts. Degree, betweenness, PageRank, connected components and community detection with networkx.
---

Use this when Drake asks: who are the hubs in this network? Who connects the groups? Are there clusters, and who sits in each?

- Build the graph from rows of pairs (follower and followed, referrer and referred): `nx.from_pandas_edgelist(df, "src", "dst", create_using=nx.DiGraph)`. Decide directed or not, and whether repeated pairs add weight.
- First read the size: `G.number_of_nodes()`, `G.number_of_edges()`, `nx.number_connected_components(G)` (use `weakly_connected_components` on a directed graph), the degree spread. Run every measure per component if there are several.
- Degree centrality counts direct links. For a directed graph, in-degree is reach in (followers), out-degree is reach out.
- Betweenness (`nx.betweenness_centrality`) is the share of shortest paths through a node. It finds brokers between groups, and a high value with a middling degree marks a bridge.
- PageRank (`nx.pagerank`) gives standing passed along links: a link from a well-linked node counts for more. It suits directed graphs of follows or links.
- Communities: `nx.community.louvain_communities(G, seed=1)` needs a seed because it is random. Report modularity with `nx.community.modularity(G, com)`; above about 0.3 means groups are denser inside than out. Compare two methods (`greedy_modularity_communities`); if they disagree on group count, say so.
- Betweenness on big graphs is slow; pass `k=` to sample nodes, and state it.
- Remove the top hubs (`G.remove_nodes_from`) and recount components to see how much a network depends on them.
- Weight links by interaction counts when you have them. An unweighted graph treats a like and a long thread alike.
- These are descriptions of structure. A central account is not shown to cause spread; read the causal-inference skill before saying a link moved behavior.
- Check: the node list matches the source (isolated accounts drop out of an edge list), and a few top nodes make sense when you look them up.

Computed example (networkx's bundled Zachary karate club, 34 members, 78 ties, 1 component, average degree 4.59):
- the top three by degree are nodes 33 (0.515), 0 (0.485), 32 (0.364). Betweenness puts 0 first (0.438), then 33 (0.304), then 32 (0.145). PageRank orders 33 (0.097), 0 (0.089), 32 (0.076). Louvain with seed 1 finds 4 groups of 11, 5, 4 and 14 at modularity 0.444; greedy modularity finds 3 groups of 17, 9 and 8 at 0.411. The two known clubs split the 4 groups with one member out of place. Removing nodes 0 and 33 leaves 3 components.

The same shape answers: which accounts in a client's follower graph are the best hubs to engage, which clusters of a platform's members share a set of data points, which referrers connect separate groups of a consulting firm's contacts.

Report: graph size and components, the top nodes by each measure with the values, communities with modularity and seed, the method used on large graphs, and what the result does not show.
