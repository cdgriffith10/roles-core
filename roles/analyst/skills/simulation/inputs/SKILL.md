---
name: simulation-inputs
description: Choosing and fitting the random inputs of a simulation. Empirical resampling against a fitted distribution, chi-square and KS goodness of fit with scipy, and drawing values by inverse transform.
---

Use this when Drake asks: what distribution should the service times, order sizes or reply delays follow, does this fitted curve match the data, can I resample the numbers I have, how do I draw from a distribution I fitted?

- Start with a histogram and the coefficient of variation `sd / mean`. A value near 1 points to exponential, below 1 to gamma or Erlang (steadier than exponential), above 1 to lognormal or a mixture.
- Resample the observed values (`rng.choice(data, n)`) when you have 100 or more and the question stays inside the observed range. Resampling cannot produce a value larger than the largest you saw, so tails come out too thin.
- Fit a distribution when you need tails, a range wider than the data, or a what-if on the mean. Use `a, loc, scale = stats.gamma.fit(x, floc=0)`. Fix `loc` at 0 for times and sizes. Counts get `stats.poisson`, counts of tries until success get `stats.geom`, rates between 0 and 1 get `stats.beta`.
- Chi-square test on binned data: `stats.chisquare(f_obs, f_exp, ddof=p)`, where `p` is the number of parameters you estimated. Degrees of freedom are `k - p - 1` for `k` bins. Merge any bin whose expected count is under 3 into its neighbor (the ISYE 3030 rule). Reject if the p-value is under 0.05.
- KS test on raw values: `stats.kstest(x, 'gamma', args=(a, 0, scale))`. When the parameters came from the same data, its p-value runs too high. Use `stats.goodness_of_fit(stats.gamma, x, known_params={'loc': 0}, statistic='ks')`, which accounts for the fit.
- A test passing means the data show no clear gap; a large sample will reject any model. Read the QQ plot data too: `stats.probplot(x, dist=fitted)[1]` returns slope, intercept and r; an r well below 1 flags a poor match (0.998 for the gamma fit below).
- Draw from the fitted law by inverse transform: `fitted.ppf(rng.uniform(size=n))`, or call `fitted.rvs(size=n, random_state=rng)`. A discrete input uses `rng.choice(values, n, p=probs)`.
- Bimodal data (quick replies and slow replies, two client types) needs a mixture: draw the type first with `rng.choice`, then the value from that type's fit.
- Under 30 observations, do not fit a shape. Take a range from Drake, run the simulation at each end and report both.
- Rerun the simulation with the second-best distribution. If the answer moves, the input choice matters and the report must say so.

Worked case (ISYE 3030, L6.2 GOF lecture, example as printed): 60 observations of parts produced until a defect, tested against a geometric law, observed counts 30, 15, 10 and 5 for x = 1 to 4. The lecture leaves the probabilities blank; computed here. Estimate `p = n / sum(x) = 60 / 110 = 0.5455`. Expected counts with the last bin as x of 4 or more: 32.73, 14.88, 6.76, 5.63, all above 3. Chi-square 1.851 on `4 - 1 - 1 = 2` degrees of freedom, critical value 5.991, p = 0.396. The geometric law stands.

Computed example, 200 service times drawn from a gamma (shape 2, scale 3), coefficient of variation 0.68. Gamma fit gives shape 2.26 and scale 2.91, KS bootstrap p = 0.74. Exponential fit (mean 6.56) gives KS statistic 0.182, p = 0.0001. The exponential has more spread than the data (CV 1 against 0.68), so it would overstate queue waits.

Business uses: how long a client takes to approve a post, how long a match request sits before a reply, hours per consulting deliverable.

Report: the data count, the candidates tried, the fitted parameters, the test and its p-value, the plot check, and whether the second-best fit changed the answer.
