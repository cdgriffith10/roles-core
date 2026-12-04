---
name: clustering-partition
description: Split rows into k round groups with k-means or MiniBatchKMeans, and choose k with inertia and silhouette against a shuffled-column baseline.
---

Use this when: how many audience segments are in this client's accounts? Which k should I pick? Do these groups beat noise?

- K-means fits when the groups are roughly round and similar in size and every row must land in one group. Use `KMeans(k, n_init=10, random_state=0).fit(X)` on scaled columns (`StandardScaler`). Above about 100,000 rows use `MiniBatchKMeans`.
- Inertia (`km.inertia_`) always falls as k rises. Look for the k where the drop flattens, and treat it as a hint only.
- Silhouette (`silhouette_score(X, km.labels_)`) runs from -1 to 1. Above 0.5 is clear structure, 0.25 to 0.5 is weak, under 0.25 is close to none. Compute it for k = 2 to 6 and keep the top two.
- Silhouette on structureless data is not 0. Shuffle each column on its own (`rng.permutation`), rerun the same k range, and compare. Real groups beat the shuffled score by a clear margin.
- Check stability: fit with 10 seeds at `n_init=1` and compare labelings with `adjusted_rand_score`. Below about 0.8 the groups depend on the start.
- Compare to a truth or a past labeling with `adjusted_rand_score`. 1 means identical, 0 means chance level.
- Read `km.cluster_centers_` after `scaler.inverse_transform` so each group's profile is in the data's units.
- Assign a new row with `km.predict(scaler.transform(new))`. Save the scaler and the model together, or the rule is lost.
- Outliers drag centers. Drop or cap the far rows, or switch to the density skill, then refit.
- A group under 5% of the rows rarely supports its own campaign. Merge it or say so.

Computed example (script scratchpad/sub/clustering/partition.py):
- 300 accounts built from 3 planted groups of 120, 100 and 80, with followers in thousands and engagement rate in percent.
- Silhouette on scaled data: k=2 0.605, k=3 0.787, k=4 0.697, k=5 0.600.
- Inertia falls 268.4, 43.0, 30.3, 24.7 for k=2 to 5, with the bend at 3.
- Shuffled columns give 0.492, 0.588, 0.639 for k=2 to 4, so 0.639 at k=4 shows noise alone scores high, and 0.787 clears it by 0.15.
- Ten seeds gave a minimum ARI of 1.0.
- ARI against the planted groups is 0.968.

Business uses: segment a client's followers by reach and engagement to pick content tiers; group posting-tool users by weekly volume and feature use; group profiles on the matching platform by answered data points.

Report: k with silhouette and runner-up, the shuffled-column score, seed stability, each group's size and profile in original units, and the assignment rule.
