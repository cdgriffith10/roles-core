---
name: partial-pooling-empirical-bayes
description: Shrinking raw rates toward a common prior fitted from the data. Beta-binomial for clicks, replies and conversions per group.
---

Use this when you ask: which posts, clients or cities have the best click rate, when some have 13 impressions and some 400? How far should I trust a 7.7% from a small group?

- The method fits when each group has k successes out of n trials and you want a rate per group. It is the fast, closed-form cousin of the full multilevel model.
- Model: each group's true rate p comes from Beta(a, b); the data are Binomial(n, p). The group's posterior is Beta(k + a, n − k + b), with mean (k + a)/(n + a + b).
- Fit a and b by maximizing the marginal likelihood: `scipy.stats.betabinom.logpmf(k, n, a, b).sum()` with `scipy.optimize.minimize` on log a and log b.
- Read a + b as the prior's worth in trials. A group with n well under a + b moves most of the way to the prior mean a/(a + b); a group with n well over it barely moves.
- The a and b are fixed at their best values, so the intervals ignore uncertainty in the prior. With fewer than about 20 groups, use the bayesian sub-skill instead.
- Get the interval from the posterior: `stats.beta.ppf([.05, .95], k + a, n − k + b)`.
- Use one prior per comparable set. A prior fitted across platforms whose base rates sit far apart pulls every group toward a mean that fits none. Fit per platform or add predictors (multilevel sub-skill).
- Zero successes in a small group gives a pooled rate above 0, which is right: 0 of 10 does not mean a 0% rate.
- Compare raw and pooled on later data. Pooled should win on error and log-likelihood; if it does not, the groups differ more than the prior allows.

Worked case (computed example, simulated):
- 30 groups, impressions 10 to 400, true click rates near 5%. The fit gives a = 46.4, b = 862.9, prior mean 0.0511, worth 909 trials.
- A group with 13 impressions and 1 click has raw 0.077, pooled 0.051, 90% interval 0.040 to 0.064.
- The top three raw groups all sit at 0.076 to 0.078; after pooling they sit at 0.055 to 0.056.
- Root mean square error against the true rates falls from 0.0165 raw to 0.0088 pooled.

The same shape answers: which captions earn the highest save rate per client, which match suggestions get accepted most often by city, which consulting lead sources close the most deals.

Report: the fitted prior mean and its worth in trials, raw and pooled rates with intervals for the groups Drake named, how far each moved, and the holdout comparison.
