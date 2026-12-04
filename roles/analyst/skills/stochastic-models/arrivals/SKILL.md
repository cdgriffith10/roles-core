---
name: stochastic-models-arrivals
description: Whether arrivals follow a Poisson process, and what to do when they do or do not. Dispersion and exponential-gap tests, merging and splitting streams, time-varying rates.
---

Use this when Drake asks: are these arrivals random enough for a queue formula? What is the rate into each branch after I split a stream? How many arrivals should I expect in a window, and what counts are unusual?

- A Poisson process has independent counts in separate windows and a count that depends only on window length. Gaps are exponential with mean 1/λ, and the count in a window of length t is Poisson(λt).
- Dispersion test on counts per equal window: D = (n − 1) × s² / mean, compared with chi-square on n − 1 degrees of freedom. D far above n − 1 means bursts (variance above mean). D far below means the stream is more regular than Poisson.
- Gap test: `statsmodels.stats.diagnostic.lilliefors(gaps, dist="exp")`. The plain `scipy.stats.kstest` p-value is wrong when you estimate the mean from the same gaps.
- Also report the CV of the gaps (standard deviation over mean). Poisson gives 1. A CV near 1.5 or more means bursts, and Poisson-based waits understate the real ones.
- Merging: independent Poisson streams with rates λ1 and λ2 give a Poisson stream at λ1 + λ2. Splitting: send each arrival to branch i with probability p_i, and branch i is Poisson at p_i × λ, independent of the others. Splitting by a rule (alternate, by size) breaks this.
- A rate that changes by hour or weekday is a non-homogeneous process. The expected count in (s, t] is the integral of λ(u). Fit one rate per bucket, and queue formulas apply inside a bucket where the rate is steady.
- Choose the bucket where the rate is flat. If counts per bucket still show D far above n − 1 after bucketing, arrivals cluster (campaigns, reposts), and the simulation skill takes over.
- Test counts and gaps at the same time bucket Drake will model. Pooling a quiet week and a launch week fakes overdispersion.
- Trap: timestamps rounded to the minute or batch-logged create many zero gaps. Check the smallest gap before you test.
- Check: n windows is at least 30, and the mean count per window is at least 5 for the chi-square reading to hold.

Worked case (ISYE 3232, 3ExpoPoisson notes, Examples 3.13 and 3.14; inputs as printed, answers computed here):
- A hair shop gets haircut, color and perm walk-ins at 2, 1 and 0.5 per hour. Merged rate 3.5 per hour, mean gap 60 / 3.5 = 17.14 minutes.
- A server gets 10 jobs per hour, 50% to processor A. A sees 5 per hour, mean gap 12 minutes.

Computed example (numpy seed 1, 200 days): Poisson draws with mean 12 give mean 11.74, variance 11.46, D = 194.2 on 199 df, p = 0.84. Negative-binomial draws with mean 12.7 give variance 52.9, D = 827, p near 0. Exponential gaps pass Lilliefors (p = 0.70); gamma(5) gaps, CV 0.41, fail (p = 0.001).

The same checks apply to client DMs per hour, scheduled posts hitting the posting tool per minute, signups to the matching platform per day, and inbound consulting leads per week.

Report: the bucket used, mean and variance of counts, D with p, gap CV, the verdict on Poisson, and the rate per bucket if it varies.
