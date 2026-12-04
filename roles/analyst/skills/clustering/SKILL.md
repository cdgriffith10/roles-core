---
name: clustering
description: Find natural groups among the rows when no labels exist. Segmentation with k-means and its kin.
---

- Name the decision the groups will feed before you cluster. Groups that change no decision are trivia.
- Pick features for that decision, and scale them. Unscaled, the column with the widest range decides every distance.
- Look at the shape first. K-means expects round groups of similar size; stretched, nested or noisy groups need a density or hierarchical method. With many correlated features, reduce dimensions first and say what each new axis means.
- Choose the number of groups with a stated reason (silhouette, elbow, and whether Drake can name each group), and report the runner-up count too.
- Clustering finds groups in pure noise. Run the same method on the data with each column shuffled on its own; real groups must beat that.
- Rerun with other seeds and on resamples. Groups that reshuffle are not real.
- Describe each group by its size and by how it differs from the whole, then validate against something the clustering never saw: an outcome, or a later period.
- Report the groups, their profiles, their stability, and the rule that assigns a new row.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/clustering/<name>/SKILL.md when its line fits the work, and not before.
- partition: how many segments, and do they beat noise: k-means and MiniBatchKMeans, inertia, silhouette, shuffled-column baseline, seed stability.
- hierarchy: groups that nest, or a tree to cut at several sizes: scipy linkage (Ward, average, single, complete), merge heights, cophenetic correlation.
- density: odd-shaped groups, outliers, unknown group count: DBSCAN and HDBSCAN, eps from the k-distance curve, noise share.
- mixture: borderline rows and groups of unequal spread: GaussianMixture, BIC, membership probabilities.
