---
name: partial-pooling-ranking
description: Ranking groups from pooled estimates. Rank intervals, the chance a group is in the top few, which groups separate, and a holdout test of the pooling.
---

Use this when you ask: which clients, posts or cities are the top 3? Can the data tell the best from the second best? Did pooling help, or did it blur real differences?

- Rank from pooled estimates, never from raw rates. Raw rates fill both ends of a ranking with the smallest groups.
- Draw from each group's posterior and rank within each draw. For beta posteriors: `rng.beta(k + a, n − k + b, size=(G, 4000))`, then `(-draws).argsort(0).argsort(0) + 1` gives ranks, 1 for best.
- Report per group: the posterior mean, the 90% interval of its rank (`np.percentile(ranks, [5, 95], axis=1)`), and P(in top k) = `(ranks <= k).mean(1)`.
- A rank interval that spans most of the list means the data cannot place that group. Say so; do not hand over a league table.
- Pairwise question: P(best > second) = `(draws[i] > draws[j]).mean()`. Near 0.5 is a coin flip. Name 0.95 as the bar for "the data tells them apart".
- Holdout test: split each group's data by time, fit on the first part, score on the second. Compare mean squared error and `stats.binom.logpmf(k2, n2, rate).sum()` for raw and pooled rates. Clip raw rates away from 0 and 1 so the log-likelihood stays finite.
- Test the pick itself: take the top 3 by raw and the top 3 by pooled, then average their rates in the later data.
- If the pooled model has no spread (the prior's worth is far above group sizes), most ranks collapse and the honest answer is "no group stands out".
- Account for how many groups you rank. With 30 groups, one at the 95th percentile is expected by chance.

Worked case (computed example, simulated):
- 30 groups, impressions 10 to 400, true rates near 5%. Top five by pooled mean: 0.054 to 0.056, each with a 90% rank interval from 1 to about 25, P(top 3) from 0.17 to 0.24.
- No group has a rank interval narrower than 10 places, and P(best > second) is 0.50.
- Holdout: mean squared error 0.000618 raw against 0.000427 pooled; log-likelihood −81.1 raw against −71.9 pooled.
- In the later data the raw top 3 average 0.0448, the pooled top 3 average 0.0574, and all groups average 0.0441.

The same shape answers: which clients to feature as case studies, which cities to launch a matching service in first, which lead sources to fund.

Report: the pooled ranking with rank intervals, the groups that separate from the rest, P(best > second), and the holdout scores for raw and pooled.
