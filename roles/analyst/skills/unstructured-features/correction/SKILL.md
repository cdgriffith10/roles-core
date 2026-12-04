---
name: unstructured-features-correction
description: Fix estimates built on error-prone labels by using a random gold sample, with a design-based moment correction written in numpy and a bootstrap interval.
---

Use this when: my model-labeled column feeds a prevalence, a group gap or a slope, and the labeler makes mistakes. How far off is the naive number? What do I report?

- The problem: a labeler that errs more on high-outcome rows shifts every estimate that uses its labels. More rows do not fix it. Raw-label estimates keep the bias at any n.
- The fix needs a gold sample drawn at random from all rows, with a known inclusion probability. Convenience samples cannot correct anything.
- Design-based correction for a mean: `est = pred.mean() + (gold_label - gold_pred).mean()`. All rows contribute their predicted label; the gold rows add the average error back. The standard error comes from the gold errors: `(gold_label - gold_pred).std(ddof=1) / sqrt(n_gold)`.
- Apply the same correction to each moment the estimate needs. For a binary label L and outcome o, correct E[L] and E[o·L] the same way, then `slope = (E[oL] - mean(o)·E[L]) / (E[L]·(1 - E[L]))`.
- With unequal sampling (oversampled rare labels), weight each gold row by 1 over its inclusion probability. The R package `dsl` implements the general method; no Python call for it was tested here.
- Get the interval by bootstrap: resample gold rows and non-gold rows separately, keeping their counts, and rerun the whole correction 500 or more times with `np.percentile`.
- Compare three numbers: the naive estimate, the gold-only estimate (valid, but wide), and the corrected one. The corrected one should sit near the gold-only value with a tighter interval than it.
- If naive and corrected agree, the labeler errors did not line up with the outcome. Say so.
- Prevalence from known error rates: `(pred_rate + specificity - 1) / (sensitivity + specificity - 1)`. It assumes the error rates are the same in every group, which fails when errors track the outcome.
- Keep the gold sample size in the report. Corrected standard errors grow as the sample shrinks, and under about 100 gold rows the interval is wide.

Computed example (script scratchpad/sub/unstructured-features/correct.py):
- 5,000 posts, true label L = video post (about 31%), outcome o = 2 + 1.0·L + noise.
- The simulated labeler says "video" more often when o is high.
- Gold sample: 300 random posts.
- True prevalence 0.309; labeler prevalence 0.352; corrected 0.299 (standard error 0.0154); the error-rate formula gives 0.302.
- Slope of o on L with every label known: 0.949. Naive slope on model labels: 1.215.
- Gold-only slope: 1.070. Corrected slope: 1.063, bootstrap interval 0.914 to 1.188, which covers 0.949.

Business uses: the share of a client's comments that are complaints, from a model tagger; the engagement gap between post types a model tags; match rates on platform bios classified by a model.

Report: the naive, gold-only and corrected numbers side by side with intervals, the gold sample size and draw, and the labeler's error rates.
