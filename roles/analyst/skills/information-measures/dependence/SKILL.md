---
name: information-measures-dependence
description: Find which columns carry information about an outcome with scikit-learn mutual_info_regression, mutual_info_classif, mutual_info_score and a shuffled-outcome baseline.
---

Use this when: which of these columns relate to the outcome, including in curves a correlation misses? Does post format tell me anything about whether a post hits? Which columns are worth keeping?

- Mutual information (MI) is 0 for independent columns and grows with any dependence, linear or not. Use it as a screen before a model, not as a size of effect.
- Number column and number outcome: `mutual_info_regression(X, y, random_state=0)`. Number columns and a class outcome: `mutual_info_classif(X, y, random_state=0)`. Both estimate from nearest neighbors, so they are noisy; set `random_state`.
- Two label columns: `mutual_info_score(a, b)` in nats, divided by `np.log(2)` for bits. `normalized_mutual_info_score(a, b)` rescales to 0 to 1 for comparing pairs.
- Always compute a shuffled baseline: permute the outcome 100 to 500 times, recompute, and take the 95th percentile. MI above that line is evidence of dependence. Raw MI values mean little alone.
- Many-level labels inflate MI. A user ID with 200 levels on 500 rows scores high with any outcome. Use the shuffled baseline, merge rare levels, or leave ID-like columns out.
- MI says nothing about direction or sign. Follow a hit with a plot or a group table to see what the relation is.
- Two columns can each have low MI with an outcome and high MI jointly (an XOR pattern). MI screens one column at a time.
- Compare MI with Pearson correlation. High MI with near-zero correlation points to a curve, a peak or a threshold; model it with the regression curves skill.
- MI between a driver and the outcome measures association only. A confounder can create it; read the causal-inference skill before acting.
- With under about 200 rows, treat MI ranks as a rough sort and confirm on held-out rows.

Computed example (script scratchpad/sub/information-measures/mi.py):
- 500 rows.
- y = x squared plus noise, x uniform on -3 to 3, z pure noise. Pearson correlation of x and y is 0.080. MI with y is 1.541 nats for x and 0.000 for z. The shuffled baseline for x has mean 0.014 and 95th percentile 0.056.
- Post format (reel 40%, image 40%, text 20%) against a hit flag (60% for reels, 30% otherwise): MI is 0.0503 nats, 0.0726 bits, NMI 0.0591. The permutation 95th percentile is 0.0059, so the dependence is real and small.
- A random ID column with 200 levels against the same hit flag scores 0.224 nats, four times the format's, with no relation.

Business uses: screen which post attributes carry signal about reach for a client; screen which profile answers relate to a successful match; find which intake fields predict a consulting lead closing.

Report: the estimator, n, each MI with its shuffled-outcome 95th percentile and the unit, and how many-level columns were handled.
