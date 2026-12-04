---
name: clustering-mixture
description: Soft group membership with Gaussian mixtures (sklearn GaussianMixture), choosing the group count by BIC and reading membership probabilities.
---

Use this when: some rows sit between two groups and I want a probability, not a hard label. Groups differ in spread or size. I want a statistical test for how many groups.

- A Gaussian mixture models the data as k bell-shaped clouds, each with its own center, spread and weight. Each row gets a probability of belonging to each cloud.
- Fit with `GaussianMixture(k, covariance_type="full", n_init=5, random_state=0).fit(X)`. Check `g.converged_` is True. `covariance_type="diag"` uses fewer parameters for small samples or many columns.
- Choose k by BIC: `g.bic(X)`, lower is better, fit for k = 1 to 6. A difference under 10 between two k is weak evidence, so take the smaller k. `g.aic(X)` favors more groups; report BIC first.
- Read soft membership with `g.predict_proba(X)`. Count rows whose top probability is under 0.8: those rows are borderline, and the count says how separable the groups are.
- Hard labels come from `g.predict(X)`. It handles unequal spread and size where k-means does not, since k-means assumes equal round groups.
- `g.weights_` gives group shares, `g.means_` the centers, `g.covariances_` the spreads. Profile each group from these.
- New rows get `g.predict_proba(new)`. The assign rule is built in.
- Each cloud assumes a bell shape. Skewed columns (follower counts, revenue) need a log first.
- Parameters grow fast with columns: a full covariance has d(d+1)/2 values per group. With fewer than about 10 rows per parameter, use `diag` or reduce columns.
- A mixture can fit one skewed group as two clouds. Check that each cloud is something Drake can name.

Computed example (script scratchpad/sub/clustering/mix.py):
- 400 points, 300 from a round cloud at (0, 0) and 100 from a tall narrow cloud at (2.5, 0).
- BIC for k = 1 to 5: 2804.5, 2684.0, 2715.2, 2747.9, 2774.9, so k=2 wins by 31 over k=3.
- The fit recovers weights 0.75 and 0.25 and centers near (0.01, 0.14) and (2.50, -0.19).
- ARI against the true groups is 0.816 for the mixture and 0.547 for k-means with k=2. 28 of 400 rows have a top probability under 0.8.

Business uses: score each lead or client by probability of being a high-spend type; give a follower a share-of-segment instead of a forced label; match profiles on the platform by overlapping segment probabilities.

Report: k with BIC for it and the runner-up, group weights, centers and spreads in data units, the count of borderline rows, and the covariance type used.
