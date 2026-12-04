---
name: information-measures-divergence
description: Compare two distributions with scipy.stats.entropy (KL divergence, cross-entropy), jensenshannon, the population stability index and a chi-square test, to detect drift or mismatch.
---

Use this when: has this month's audience or content mix shifted from last month's? How wrong is my forecast distribution? Do the data in production still look like the data I trained on?

- Put both distributions on the same categories, as shares that each sum to 1. For a number column, bin it with edges from the reference period and reuse those edges.
- KL divergence: `scipy.stats.entropy(P, Q, base=2)`, in bits, with P the true or reference distribution. It is 0 only when P equals Q, and it differs between directions.
- KL is infinite when Q gives zero share to a category where P has some. Add a small floor to Q (1e-9 or a pseudo-count of 0.5 per category) and state it.
- Jensen-Shannon: `scipy.spatial.distance.jensenshannon(P, Q, base=2)` returns the distance, the square root of the divergence. It is symmetric, finite, and runs 0 to 1 in base 2. Use it when neither side is the reference.
- Cross-entropy is `entropy(P) + KL(P||Q)`, which is the average bits you pay for coding P with Q. It is the log loss of a model's predicted shares.
- Population stability index: `((P - Q) * np.log(P / Q)).sum()`. A common rule: under 0.1 is stable, 0.1 to 0.25 is a moderate shift, above 0.25 is a large one. It is KL(P||Q) plus KL(Q||P) in nats.
- Sampled shares carry error. Two samples from one distribution give a positive KL, large for small n and many categories. Simulate that baseline by resampling the reference at your n, and compare the observed KL with its 95th percentile.
- For a yes-or-no on drift with counts, `scipy.stats.chisquare(observed, expected_counts)`. Expected counts under 5 per category weaken it; merge categories.
- Large shift in a small category matters less than a mid-size one in a big category; look at the per-category terms `P * log(P / Q)`.
- Report the direction used and the floor used.

Computed example (script scratchpad/sub/information-measures/kl.py):
- Last month's format shares P = 0.50, 0.30, 0.15, 0.05 and this month's Q = 0.40, 0.30, 0.20, 0.10.
- KL(P||Q) is 0.0487 bits and KL(Q||P) is 0.0542 bits. Jensen-Shannon distance is 0.1128. PSI is 0.0714, which is stable.
- Resampling one distribution P at n=50 gives a mean KL of 0.172 bits and a 95th percentile of 0.632 (zero counts floored at 1e-9); at n=500 the mean is 0.0086 and the 95th percentile 0.0215. So 0.0487 is noise at n=50 and a shift at n=500.
- A month of 100 posts counted 40, 28, 22, 10 against expected 50, 30, 15, 5: chi-square 10.4, p = 0.0155.

Business uses: alert when a client's audience mix drifts; check whether a posting-tool tagger still matches last quarter's tags; compare the user mix on the matching platform across cities.

Report: the two periods and n, the measure with its direction and floor, the resampling baseline, and the categories that contribute most.
