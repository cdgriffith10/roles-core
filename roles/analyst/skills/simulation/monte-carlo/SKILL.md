---
name: simulation-monte-carlo
description: Static Monte Carlo for one decision or one forecast with uncertain inputs. How many draws, correlated inputs, which input drives the answer, and comparing policies on shared draws.
---

Use this when Drake asks: what range could this campaign's revenue land in, how likely is a loss, which of two plans wins when demand is uncertain, how many draws are enough, which input should I pin down first?

- Monte Carlo fits when one pass of random inputs gives one outcome and nothing waits in line. If customers queue or state carries over in time, use the discrete-event sub-skill.
- Draw with `rng = np.random.default_rng(seed)` and the generator's methods (`rng.uniform`, `rng.lognormal`, `rng.beta`, `rng.choice(values, n, p=probs)`). Write the outcome as a vectorized function of the draws, not a loop.
- Standard error of a mean is `sd / sqrt(n)`. Draws needed for a half-width `e` at 95%: `n = (1.96 * sd / e)**2`. Run a pilot of a few thousand draws to get `sd`.
- A probability `p` from `n` draws has standard error `sqrt(p*(1-p)/n)`. A 5% tail needs far more draws than a mean; use at least 10,000 and quote the tail with its standard error.
- Pick distributions by the quantity: Beta for rates between 0 and 1 (click rate, conversion), lognormal for positive skewed sizes (reach, order value), `rng.choice` on observed values where you have data.
- Inputs that move together must be drawn together. For a correlation `r`, draw `z = rng.multivariate_normal([0,0], [[1,r],[r,1]], n)`, then `u = stats.norm.cdf(z)` and push each column through that input's `ppf`, for example `stats.beta.ppf(u[:,0], a, b)`. Independent draws understate the spread when inputs rise and fall together.
- Rank the inputs with `stats.spearmanr(input, outcome)[0]`. The largest absolute value names the input to measure better first; then rerun with that input's range halved to confirm.
- Compare policies on the same draws and take the paired difference `d = a - b`. Its interval is `stats.t.interval(0.95, n-1, d.mean(), d.std(ddof=1)/np.sqrt(n))`. If the interval holds 0, the draws cannot separate the policies.
- Check a closed form where one exists, for example `scipy.integrate.quad` of the payoff against the density. A gap bigger than two standard errors means a bug.
- Do not quote a single run of 100 draws as the answer. State `n`, the seed and the standard error beside every mean.

Worked case (ISYE 3232 Dai textbook, section 1.4, newsvendor simulation, as printed): demand is Uniform(10, 30), p = 10, cf = 30, cv = 4, h = 5, b = 3. The printed run of 100 draws gives average profit 33.54 for y = 15, 44.37 for y = 20 and 32.62 for y = 25. The text warns that with a small n the best policy is not guaranteed to win. Computed example on the same setup (seed 1): exact expected profit is 33.75, 45.00 and 33.75; 100 draws gave 33.86 (se 1.67), 46.43 (se 4.27) and 37.66 (se 7.30). Paired on the same draws, y = 20 beats y = 15 by 12.58, interval 4.67 to 20.48. Over 2,000 repeats of 100 draws, y = 20 came out best 99.55% of the time. At y = 20 the standard deviation of one period is 43.4, so a mean within plus or minus 1 needs about 7,200 draws, and the chance of a loss is 0.200.

Computed example, ad-campaign revenue: reach lognormal (median 50,000, sigma 0.3), click rate Beta(20, 980), conversion Beta(8, 92), $40 per sale, 100,000 draws. Mean revenue 3,346, 5th to 95th percentile 1,238 to 6,694. Spearman with revenue: conversion 0.67, reach 0.57, click rate 0.42, so conversion needs the better estimate.

Business uses: a client's campaign return range, the odds a posting-tool plan covers its costs, a consulting bid's margin across uncertain hours.

Report: the question, input distributions with their source, n and seed, the mean with its standard error, the 5th and 95th percentiles, the input ranking, and the paired difference between plans.
