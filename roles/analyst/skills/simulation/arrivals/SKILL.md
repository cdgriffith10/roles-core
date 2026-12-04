---
name: simulation-arrivals
description: Generating arrival streams for a simulation. Poisson processes, thinning and merging, rates that change by hour or day (non-homogeneous Poisson by thinning), and checking whether counts are Poisson at all.
---

Use this when Drake asks: how do I simulate customers, requests or posts arriving through the day, what happens to the rate when I split or combine streams, how do I model a lunch rush or a Monday spike, are my arrivals random enough for a Poisson model?

- A Poisson process with rate `lam` has exponential gaps with mean `1/lam`. Two equivalent draws: `np.cumsum(rng.exponential(1/lam, m))` and cut at `T`, or `N = rng.poisson(lam*T)` followed by `np.sort(rng.uniform(0, T, N))`. Draw more gaps than you need and trim.
- Splitting: keep each arrival with probability `p` (`rng.uniform(size=n) < p`) and the kept stream is Poisson with rate `p*lam`, independent of the rest. Merging: independent Poisson streams add their rates.
- When the rate changes through the day, one `lam` is wrong. For rates constant within each hour, draw `rng.poisson(rate_h)` arrivals per hour and place them with `rng.uniform(h, h+1, n)`.
- For a smooth rate `lam(t)`, thin: set `lmax >= max(lam(t))`, draw a Poisson stream at `lmax`, keep each point with probability `lam(t)/lmax`. Expected count over `(0, T]` is the integral of `lam(t)`; check your output against `scipy.integrate.quad`.
- Trap: an `lmax` below the true peak clips the rate. Compute `lmax` from the data's busiest hour, then confirm the simulated total matches the integral.
- Estimate the rate by hour from at least four to eight weeks of logs, counted per hour per day. Pool the same weekday and hour. A rate from one day is noise.
- Test the Poisson assumption on counts per slot: dispersion statistic `(n-1) * var / mean`, compared with `stats.chi2.sf(stat, n-1)`. A variance well above the mean (bursts, viral posts, campaign sends) means clustering, and plain Poisson will understate the busy hours' peaks.
- For clustered arrivals, draw counts from `rng.negative_binomial(r, r/(r+mean))`, or draw the rate itself at random each hour (a gamma rate on top of Poisson gives the same thing).
- Scheduled arrivals (appointments, queued posts) are not Poisson. Use the schedule, then add random lateness.
- Arrivals that depend on queue length (people leave when it is long) belong inside the discrete-event model, not in the stream.

Worked case 1 (ISYE 3232 Example 3.14, as printed): a server gets job requests at 10 per hour and sends half to processor A. Mean time between arrivals to A: rate 5 per hour, so 12 minutes. Computed check: 200 runs of 2,000 thinned arrivals each gave a mean gap of 12.04 minutes. The Dai textbook in the same course folder (listing 4.3) merges streams of rate 3 and 5; 200 simulated merges gave a rate of 8.00.

Worked case 2 (Dai textbook, listing 4.2, rate `sqrt(t)`; computed here on (0, 100]): thinning with `lmax = 10` gave a mean of 666.9 arrivals over 2,000 runs against the integral 666.7, and variance over mean of 0.97 (Poisson gives 1). With `lmax = 5` the mean fell to 458.5, the clipped-rate trap.

Computed example, posts per hour over an 8-hour window with hourly rates 1, 1, 2, 5, 8, 6, 4, 3: 5,000 simulated days averaged 30.04 posts against 30. Counts of mean 4 in 60 slots from a Poisson gave dispersion statistic 55.3 (p = 0.61). Counts from a negative binomial with variance 3.9 times the mean gave p near 0.

Business uses: comment and message load on a client's page after a post, signups hitting a matching platform after a campaign email, inbound inquiries at a small firm.

Report: the rate table by hour with its data window, the dispersion test result, the method used (thinning, piecewise or clustered), `lmax`, and the check of simulated against expected counts.
