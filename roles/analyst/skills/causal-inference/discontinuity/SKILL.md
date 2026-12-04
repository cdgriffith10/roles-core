---
name: causal-inference-discontinuity
description: Regression discontinuity. A score and a cutoff decide who gets the change, and units on either side next to the cutoff are the comparison.
---

Use this when you ask: does getting the offer change the outcome, when only leads scoring 60 or more got it? Did crossing the follower threshold change reach?

- The design fits when treatment switches at a known cutoff on a running variable (a score, a date, a count) and units cannot set their own score exactly.
- Center the score at the cutoff (`x = score − 60`) and fit lines on each side within a window: `smf.ols("y ~ t + x + t:x", s).fit(cov_type="HC1")`. The `t` coefficient is the jump at the cutoff, and it applies to units near the cutoff only.
- Run the fit at several window widths and show all of them. Wide windows add bias when the curve bends; narrow windows add noise. A jump that appears at one width only is weak.
- Start with local linear. Add a squared term only when the plot shows curvature, and never fit a high-order polynomial across the whole range.
- Plot binned means of y against x with the fitted lines. The jump should show to the eye before any p-value counts.
- Check for bunching: count units in a narrow band below and above the cutoff (`scipy.stats.binomtest(above, above + below, 0.5)`). A large imbalance means units steer themselves across the line.
- Check that other traits (age of account, followers) do not jump at the cutoff, using the same regression with the trait as y.
- Run placebo cutoffs where nothing changes, using only one side of the real cutoff. A jump there means the curve is not smooth.
- A rule that only raises the chance of treatment (some units above the line decline, some below get in) is a fuzzy design: estimate the jump in treatment and the jump in y, and divide, which is the instruments sub-skill.

Worked case (computed example, simulated):
- 2,000 leads, scores 0 to 100, those at 60 or more got a call, true jump 6.
- Window ±20 gives 6.22 (SE 1.13, 797 leads); ±10 gives 7.05 (SE 1.61, 408 leads); ±5 gives 5.0 (SE 2.39, 197 leads).
- Counts in the 5 points below and above: 94 and 103, binomial p = 0.57, so no bunching.
- A placebo cutoff at score 30 gives −0.71 (SE 1.18, p = 0.55).

The same shape answers: did a client's page reach change after passing a follower count that unlocks a feature, did applicants above a match score who got an intro reply more, did clients billed above a spend tier renew differently.

Report: the cutoff, the jump at each window width with its interval, the binned plot, the bunching count, the placebo result, and that the effect holds near the cutoff only.
