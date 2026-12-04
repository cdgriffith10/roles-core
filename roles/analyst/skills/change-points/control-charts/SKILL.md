---
name: change-points-control-charts
description: Watching a series as it arrives to catch a shift early. Shewhart, CUSUM and EWMA charts, their settings, false-alarm rates, and the estimated start of a shift.
---

Use this when Drake asks: is this week's engagement, reply rate or error count still normal, how fast would we notice a drop, how many false alarms will this rule give?

- First fix the in-control mean and SD from a calm stretch of at least 20 to 30 periods. Using the whole series, shift included, inflates the SD and hides the shift. Write the stretch down.
- Shewhart chart: signal when a point lies beyond mean ± 3 SD. It catches jumps of 2 SD or more and misses a shift of 1 SD for a long time.
- Tabular CUSUM, for shifts of 0.5 to 2 SD: with reference value k and limit h, `S+ = max(0, S+_prev + x - mu0 - k)`, `S- = max(0, S-_prev - (x - mu0) - k)`. Signal when either passes h. Common settings: k = 0.5 SD (tuned to a 1 SD shift) and h = 5 SD. Code it in numpy; the loop is four lines.
- EWMA: `z = lam*x + (1-lam)*z_prev`, limits mu0 ± L*SD*sqrt(lam/(2-lam)). Common settings: lam = 0.2, L = 2.86. Smaller lam finds smaller shifts and reacts slower to big ones.
- Count the cost of alarms before you set limits. Simulate in-control data (`rng.normal(mu0, sd, T)`) and record the run length to a false alarm, averaged over many runs (ARL0). Wider limits raise ARL0 and slow detection.
- The chart assumes independent points. Autocorrelated data (daily posts, cumulative counts) signals constantly; chart the residuals of an autoregressive fit, or chart weekly totals.
- For counts or rates, standardize first: (count - expected) / sqrt(expected) for Poisson counts, or chart the proportion with limits from the binomial SD.
- A signal date is the date of detection. The shift began near the last time CUSUM sat at zero before the signal; quote that as the estimated start, with the signal date beside it.
- After a signal, find the cause before resetting the chart. Reset the baseline only to a period you checked is stable.

Worked case (computed example, seed 10, in-control mean 100, SD 10, shift to 110 at period 41, run to 60):
- the 3 SD Shewhart chart gives no signal by period 60.
- EWMA (lam 0.2, L 2.86, limit ± 9.5) signals at period 46.
- CUSUM (k 5, h 50) signals at period 50 and its last zero was period 42 (true start 41).
- A simulation of in-control CUSUM gave a mean run length to false alarm of about 890 periods (ARL0, 100 runs).

Business uses: weekly reach on a client's account after an algorithm change, a posting tool's failed-post rate, the share of matches that get a reply.

Report: baseline period with its mean and SD, the chart and settings, ARL0 from simulation, signal date with estimated start, and what changed near it.
