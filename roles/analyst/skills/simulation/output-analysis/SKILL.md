---
name: simulation-output-analysis
description: Reading simulation output. Replications and confidence intervals, warm-up and run length, batch means, replication counts, and comparing scenarios on common random numbers with scipy.
---

Use this when Drake asks: how many runs do I need, how long a run, how many customers do I throw away at the start, does the new setup beat the old, or is that noise, how wide is the interval on this simulated wait?

- Decide the type first. A terminating question (one launch day, one 8-hour shift, one campaign) starts empty and ends at a set time: use replications only, with no warm-up. A steady-state question (the average week of a busy queue) needs warm-up removed.
- Independent replications: one summary number per run, each run with its own seed. Interval: `stats.t.interval(0.95, R-1, np.mean(x), stats.sem(x))`. Never treat the customers inside one run as independent; waits in a row are correlated.
- Replications needed for half-width `e`: `R = (t * s / e)**2`, with `s` from a pilot of 10 to 30 runs and `t` near 2. If the result is in the hundreds, lengthen each run or cut the variance instead.
- Warm-up: average the output over many replications at each customer index, smooth with `np.convolve(avg, np.ones(w)/w, mode='valid')`, and delete the observations before the curve levels off. Slow-draining systems (utilization above 0.85) need thousands of observations of warm-up. Err long.
- Batch means for one long run: delete the warm-up, cut the rest into 20 to 200 batches, take each batch mean, and apply the t interval across batches. Check the lag-1 correlation of batch means with `np.corrcoef(b[:-1], b[1:])[0,1]`; if it exceeds 0.2, use bigger batches.
- Percentiles need their own interval: take the percentile inside each replication (`np.percentile(waits, 90)`) and apply the t interval to those R values.
- Compare scenarios with common random numbers: build every random time from the same stored uniforms (`-np.log(U)/rate` for exponential, `dist.ppf(U)` otherwise), so each customer gets the same draw in both scenarios. Test the paired differences with `stats.ttest_rel(a, b)` or the interval on `a - b`.
- Common random numbers help only when scenarios respond in the same direction to the draws. Check by computing the correlation between the two scenarios' run means; if it is under 0.3, the pairing buys little.
- Compare more than two scenarios by building the interval on each difference from a reference, at a 95% level split across the comparisons (divide 0.05 by the number of comparisons).
- Report precision as a half-width and as a percent of the mean, so Drake can judge it.

Worked case (ISYE 3232 Dai textbook, section 2.7, as printed): one run of 10,000 customers at arrival rate 1 per 10 and service rate 1 per 7 gave mean wait 16.20720 against the exact 16.33333. Computed example (30 replications of 10,000 customers, seed 5): replication means averaged 16.47, standard deviation 1.28 across runs, interval 15.99 to 16.95. The printed gap of 0.13 is one-tenth of a run's standard deviation, so one printed run says little about the spread. Cutting the interval's half-width from 0.48 to 0.3 takes about 76 replications.

Computed example, warm-up: arrivals 1 per 10, service rate 1 per 9 (utilization 0.9, exact wait 81). Over 400 runs the first 100 customers averaged 40.6, and customers 1,000 to 3,000 averaged 78.8. Averaging a short run from empty understates the wait by half.

Computed example, common random numbers: service mean 7 against 6.5 minutes, 5,000 customers per run, 30 pairs. Exact difference 4.26. The difference's standard deviation was 0.49 on shared draws and 1.72 on separate draws, which is 12 times fewer replications for the same interval.

Business uses: whether a second moderator cuts comment response time, whether a new matching rule shortens waits, how many weeks of simulated demand cover a retainer quote.

Report: type (terminating or steady-state), warm-up removed, replications and run length, the mean with a 95% interval and half-width as a percent of the mean, and for comparisons the paired difference with its interval.
