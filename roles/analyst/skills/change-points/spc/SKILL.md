---
name: change-points-spc
description: Statistical process control setup. Choosing the chart for the data (X-bar and R, individuals, p, u), setting limits from a calm baseline, run rules, and process capability (Cp, Cpk).
---

Use this when Drake asks: what limits should we put on this measure? Is the process stable enough to promise a number? Can it meet the target or the service level we set? The control-charts sub-skill covers CUSUM and EWMA for small shifts.

- Two phases. Phase 1: take 20 to 25 calm periods, compute limits, remove points with a known cause, recompute. Phase 2: freeze those limits and judge new points against them. Limits that move with every new point hide a slow drift.
- Pick the chart by the data:
  - Several measurements per period (5 response times sampled each day): X-bar chart for the mean with an R chart for the spread.
  - One measurement per period: individuals chart, with sigma estimated as the mean moving range / 1.128.
  - A share out of n (failed posts out of posts sent): p chart, limits p̄ ± 3 × sqrt(p̄(1 − p̄)/n).
  - A count per unit of exposure (errors per 100 posts): u chart, limits ū ± 3 × sqrt(ū/n). The limits narrow when a period has more exposure.
- X-bar and R limits for subgroups of 5: X-bar limits are the grand mean ± 0.577 × R̄; R limits are 0 and 2.114 × R̄; sigma is R̄ / 2.326. The constants change with subgroup size; look them up for other sizes.
- Read the R chart first. The X-bar limits come from R̄, so a spread that is out of control makes them meaningless.
- Estimate sigma from within-subgroup spread or moving ranges, never from the SD of the whole series. The whole-series SD absorbs any shift and widens the limits.
- Run rules catch patterns inside the limits: 2 of 3 points beyond 2 sigma on one side, 4 of 5 beyond 1 sigma, 8 in a row on one side of the center. They catch small shifts sooner and raise false alarms about fourfold. Say which rules are on.
- A lower limit that computes below zero for a share or a count is set to 0, and the chart then cannot signal an improvement. Use a longer period or a larger n.
- Capability asks whether a stable process fits its limits. With lower and upper targets LSL and USL: Cp = (USL − LSL) / (6 sigma); Cpk = min(USL − mean, mean − LSL) / (3 sigma). Cpk below 1 means the process misses the target more than 0.27% of the time even when nothing is wrong; 1.33 is a common floor.
- Compute capability only after the chart shows control, and give it an interval when the baseline is short. An unstable process has no one capability number.
- Control limits come from the data and say what the process does. Target limits come from the client and say what is wanted. Keep them on separate lines of the chart.

Worked case (computed example, seed 3, 25 days with 5 response times each, true mean 50 and SD 2, targets 44 to 56):
- Grand mean 49.95, R̄ 5.25, sigma 5.25 / 2.326 = 2.26. X-bar limits 46.92 to 52.98; R limits 0 to 11.10. No point outside either chart.
- Cp = 12 / (6 × 2.26) = 0.89 and Cpk = 0.88. The true values are 1.00; this baseline of 25 subgroups came in a tenth low, which is why a short baseline needs an interval.
- True miss rate at mean 50: 2,700 per million. If the mean drifts to 52, Cpk falls to 0.67 and the miss rate rises to 22,800 per million.
- p chart, 200 posts a week with 4% failing: limits 0 to 8.2%. u chart at 3 errors per 100 posts: upper limit 8.2 per 100 for a week of 100 posts and 6.3 for a week of 250.
- Simulated in-control run length to a false alarm: 369 periods with the 3 sigma rule alone, 90 with the three run rules added (4,000 runs).

The same shape answers: is a client's weekly posting error rate in control, can the team promise a reply inside 24 hours, did the share of matches that get a first message leave its usual band.

Report: the chart and why, the baseline period, the limits and the sigma estimate, the rules in force with their false-alarm rate, signals with dates, and Cp and Cpk with the targets used.
