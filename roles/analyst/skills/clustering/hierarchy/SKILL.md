---
name: clustering-hierarchy
description: Build a tree of nested groups with scipy linkage (Ward, average, single, complete), cut it at a height, and check it with the cophenetic correlation.
---

Use this when: do these items nest into families and sub-families? I want a tree I can cut at different sizes. The data has few rows and I want to see every merge.

- Hierarchical clustering starts with every row alone and merges the closest pair until one group is left. You pick the number of groups after the fact by cutting the tree, so one fit serves many k.
- Call `Z = linkage(X, "ward")` on scaled numeric columns. For a precomputed distance use `linkage(pdist(X, metric), method)`; Ward needs raw rows with Euclidean distance.
- Ward merges to keep groups compact and similar in size. Average links suit mixed shapes. Complete links give tight groups. Single links chain: one stray point between two groups joins them, so use it only to find chains on purpose.
- Read the merge heights `Z[:, 2]`. A big jump between consecutive heights marks a natural cut: cut right below the jump.
- Cut with `fcluster(Z, k, "maxclust")` for a count, or `fcluster(Z, t=height, criterion="distance")` for a height. Equivalent: `AgglomerativeClustering(k, linkage="ward").fit_predict(X)`.
- `cophenet(Z, pdist(X))` returns a correlation between the tree's distances and the real ones. Above 0.7 the tree fits the data; compare linkages by it. It runs high on data with clear groups, so a low value is the useful signal.
- `dendrogram(Z)` draws the tree. Label leaves with names Drake knows, so each branch can be read.
- Cost grows with n squared in memory. Above about 10,000 rows, cluster a k-means summary (a few hundred centers) or a sample.
- For categories or text, give a distance that fits (Jaccard, cosine) and use average links.
- A tree has no assign rule for new rows. Assign each to the nearest group center, or refit.

Computed example (script scratchpad/sub/clustering/hier.py):
- 140 rows, three planted blobs of 40, 40 and 60, the first two close together.
- Ward merge heights for the last four merges: 0.87, 1.12, 2.54, 23.39.
- The jump from 2.54 to 23.39 says 2 broad groups (sizes 60 and 80, silhouette 0.907).
- The smaller jump from 1.12 to 2.54 supports 3 (sizes 60, 41, 39, silhouette 0.736).
- Four groups drop to silhouette 0.462, so the cut at 4 splits a real blob.
- Cophenetic correlation was 0.99 for all four linkages, which shows it cannot separate linkages on clean data.
- Single linkage on a 30-point line plus one stray point cut at k=2 gave sizes 30 and 1.

Business uses: a tree of content topics for a client, cut as broad pillars or narrow series; nest consulting clients by service mix; nest user profiles on the matching platform into families.

Report: linkage and distance, merge heights near the cut, the cut and the runner-up, cophenetic correlation, and group sizes.
