---
name: clustering-density
description: Find groups of any shape and flag outliers with DBSCAN and HDBSCAN from scikit-learn, choosing eps from the k-distance curve.
---

Use this when: k-means cuts my groups in the wrong places. Some rows belong to no group at all. I do not know how many groups there are.

- Density methods grow a group wherever rows pack tightly, so they find curved or uneven groups and label sparse rows as noise (label -1). They need no k.
- `DBSCAN(eps=e, min_samples=m).fit_predict(X)` has two settings. `min_samples` starts at 5, or twice the number of columns for many columns. `eps` is the neighbor radius, in scaled units, so scale first.
- Choose eps from the k-distance curve: `NearestNeighbors(n_neighbors=m).fit(X).kneighbors(X)[0][:, -1]`, sorted. Take eps near the bend, or near the 90th to 95th percentile when the bend is vague.
- Sweep eps and print the group count and the noise count at each value. Too small gives many tiny groups and mass noise. Too large merges everything into one group. Pick the plateau between.
- `HDBSCAN(min_cluster_size=15)` (sklearn 1.3 and later) drops eps and handles groups of different density. Pass `copy=True` to silence the version warning. Start here when densities differ.
- Report the share of noise rows. Over about 30% means the settings are off or the data has no groups.
- Noise rows are a finding: unusual accounts, bots, or data errors. List a few and look at them.
- DBSCAN has no `predict`. Assign new rows to the nearest core point's group with a nearest-neighbor lookup, or refit.
- Density breaks in many dimensions, because distances bunch up. Reduce to 5 to 10 dimensions first (PCA) and say what the axes mean.
- Compare with `KMeans` on the same data. If the two agree, take k-means for its simpler rule.

Computed example (script scratchpad/sub/clustering/dens.py):
- Two interleaved half-moons of 150 points each, noise 0.06, plus 15 uniform stray points.
- K-means with k=2 scores ARI 0.461.
- DBSCAN with min_samples=5: eps 0.1 gives 25 groups and 125 noise rows; eps 0.2 gives 2 groups and 17 noise; eps 0.3 gives 2 groups and 10 noise; eps 0.5 gives 1 group.
- At eps 0.2 the ARI on the 300 moon points is 0.974.
- HDBSCAN with min_cluster_size=15 gives 2 groups, 17 noise rows and ARI 0.967 with no eps.

Business uses: flag accounts with posting or follower patterns unlike any segment; find clusters of profiles on the matching platform with uneven density; spot clients whose billing pattern fits no group.

Report: the method and settings, how eps was chosen, group count, noise share, and a look at the noise rows.
