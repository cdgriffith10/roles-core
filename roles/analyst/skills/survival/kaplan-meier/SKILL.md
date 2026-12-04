---
name: survival-kaplan-meier
description: Survival curves and group comparisons without a model. Kaplan-Meier estimates, medians, restricted mean time, and the log-rank test.
---

Use this when Drake asks: how long do clients stay, what share is still active at month 12, do two groups last different lengths of time, what is the average lifetime when many are still open?

- Build one row per case: `duration` (time from start to event or to the data cutoff) and `event` (1 if the event happened, 0 if the case is still open).
- Fit with `KaplanMeierFitter().fit(durations, event_observed, label='A')`. Read `.median_survival_time_`, `.predict(12)` for S(12), and `.confidence_interval_survival_function_` for the band.
- The median has its own interval: `lifelines.utils.median_survival_times(kmf.confidence_interval_)`. If the curve never falls below 0.5, the median is infinite. Report "not reached" and quote a percentile or S(t) at a fixed time instead.
- The mean of the curve is undefined when the curve stops above zero. Use the restricted mean, `lifelines.utils.restricted_mean_survival_time(kmf, t=24)`: average time alive within the first 24 periods. Pick t before looking at the groups, and use the same t for every group.
- Compare groups with `lifelines.statistics.logrank_test(durA, durB, eventA, eventB)` (or `multivariate_logrank_test` for 3 or more). It weights all times equally and loses power when the curves cross. Plot first; if they cross, report S(t) at fixed times for each group.
- The log-rank p-value says the curves differ. Quote the gap in S(t) or in the median, with intervals, as the size.
- The tail of the curve rests on a few cases. Read the number at risk at each time (`kmf.event_table`) and cut the quoted range where fewer than about 10 remain.
- Censoring must not depend on the outcome. If clients who are about to leave get dropped from the data early, the curve climbs too high.
- A mean over closed cases only shrinks the answer, because the long survivors are the open ones.
- Compare groups only when their entry dates and follow-up windows are alike; a group that joined later has had less time to show long survivors.

Worked case (computed example, seed 1, 200 clients per plan, exponential lifetimes with means 14 and 9 months, cutoff uniform on 0 to 24 months):
- plan A has 54% still open, plan B 36%. Median 11.0 months (95% interval 8.6 to 14.7) for A, 6.4 for B. S(12) is 0.49 for A and 0.28 for B. Log-rank chi-square 15.7, p = 7.5e-05.
- Restricted mean over 24 months: 12.6 for A, 8.8 for B. The mean of closed cases alone gives 6.3 and 5.2, which narrows the gap and understates both.

Business uses: retention of a social media client by package, time from signup to first post in the posting tool, time until a matched pair of users stops messaging.

Report: n, share open, S(t) at the fixed times Drake cares about with intervals, the median or "not reached", the restricted mean with its t, and the log-rank p beside the gap in S(t).
