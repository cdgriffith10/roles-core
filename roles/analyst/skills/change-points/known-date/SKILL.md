---
name: change-points-known-date
description: Testing a shift at a date Drake names, such as a launch or a policy change. Chow test, supremum-F, CUSUM of residuals, and segmented regression for level and slope changes.
---

Use this when Drake asks: did the new pricing, the app update or the algorithm change move the series, by how much in level and in trend, and is the date I picked the right one?

- Segmented regression is the main tool. With D = 1 from the change date k on: `y ~ 1 + t + D + D*(t - k)`. The D coefficient is the jump in level at k; the last coefficient is the change in slope. Fit with `sm.OLS(y, Z).fit(cov_type='HAC', cov_kwds={'maxlags': 4})` so standard errors allow autocorrelation.
- Chow test for a break at a known k: fit the pooled model and each side, then `F = ((RSS_pooled - RSS_1 - RSS_2)/p) / ((RSS_1 + RSS_2)/(n - 2p))`, with p parameters per side, compared with F(p, n-2p). Statsmodels has no Chow function; compute it from three `sm.OLS(...).ssr` values.
- Never pick the date after looking at the plot and then use the Chow p-value. Searching dates is a different test: take the largest F over dates in the middle 70% of the data (supremum-F), and judge it against Andrews critical values, not F tables. The usual F p-value is far too small.
- Test with no date: `statsmodels.stats.diagnostic.breaks_cusumolsresid(fit.resid, ddof=2)` returns the statistic, p-value and critical values for parameter stability. It shows that something moved, not when.
- Autocorrelated noise with no break gives small Chow p-values. Check Durbin-Watson on the segmented fit, and use HAC errors for the jump.
- Confirm the series did not change mix or definition at that date; list other events within a few weeks of it.
- The jump and the slope change trade off against each other, so read both with their intervals. A jump of 50 with a slope change of -0.2 per week can describe the same pattern as a jump of 40 with none.
- A before and after comparison with no comparison series cannot separate the change from other events. Hand the cause to the causal-inference skill, and use a comparison series if one exists.
- Keep at least 10 periods on each side, more if noise is high.

Worked case (computed example, seed 12, 104 weeks, trend 1.5 per week, true jump of 40 at week 52, noise SD 15):
- Chow at week 52 gives F = 44.1, p = 1.8e-14.
- At a wrong date, week 30, F = 2.9, p = 0.057.
- The supremum-F search picks week 52.
- Segmented fit with HAC errors: jump 50.2 (SE 6.3), slope change -0.21 per week (SE 0.19); the true jump is 40 with no slope change.
- On a separate series with AR(1) noise (0.8) and no break, the Chow p-value at week 52 is 0.013, a false positive.

Business uses: engagement before and after a platform algorithm update, signups after a pricing change on the matching platform, a client's leads after a rebrand.

Report: the date and why it was chosen, jump and slope change with HAC intervals, supremum-F or CUSUM result, Durbin-Watson, and what else changed near the date.
