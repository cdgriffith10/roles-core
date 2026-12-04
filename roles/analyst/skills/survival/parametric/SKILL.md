---
name: survival-parametric
description: Survival with a named lifetime distribution. Exponential, Weibull, log-normal and log-logistic fits, the hazard shape, comparison by AIC, and extrapolating past the data.
---

Use this when Drake asks: is the risk of leaving falling, flat or rising with tenure, what is the failure rate per month, how many will still be here at month 36 when we only have 18 months of data?

- Exponential: constant hazard. Rate = events divided by total time at risk, `ExponentialFitter().fit(d, e)`; its `lambda_` is the mean time, so rate = 1/lambda_. With no censoring this is ISYE 3030 L3.1/3.2's 1/X̄ (as printed: the MLE of λ is 1/X̄, and of S(x) is e^(−x/X̄)). With censoring, divide events by the sum of all durations, open cases included, not by the mean of closed ones.
- Weibull: `WeibullFitter().fit(d, e)` gives `rho_` (shape) and `lambda_` (scale). rho_ below 1 means the hazard falls with tenure (early churn), 1 is constant, above 1 rises (wear-out). Check whether the interval for rho_ includes 1 before saying the hazard is not flat.
- Other families: `LogNormalFitter`, `LogLogisticFitter`. They allow a hazard that rises, then falls.
- Choose among fits by `AIC_` (lower wins; a gap under 2 is a tie), then overlay the fitted curve on the Kaplan-Meier curve. A fit with the best AIC that misses the KM curve in the middle is wrong for the middle.
- Percentiles: `wf.percentile(0.1)` is the time when 90% have survived; `wf.median_survival_time_`; `wf.survival_function_at_times(12)`.
- Drivers: `WeibullAFTFitter().fit(df, 'duration', 'event')`. The coefficient exponentiated, `exp(coef)`, multiplies the time scale: 1.3 means events come 30% later. This is a time ratio, the reverse direction of a hazard ratio.
- Extrapolation beyond the last observed time rests on the family alone. Quote it as a scenario next to the observed range and name the family.
- Different groups can have different shapes; fit each, or use the Cox skill when only the ordering matters.
- A mixture of two kinds (some users never leave) shows as a KM curve that flattens above zero; the plain families will not fit it. Report the flat share from the KM curve.

Worked case (computed example, seed 3, 400 users, 213 events, Weibull true shape 0.7 and scale 20 months, cutoff uniform on 0 to 40):
- AIC is 1668.0 for Weibull, 1675.0 log-logistic, 1701.2 log-normal, 1706.5 exponential.
- Weibull shape 0.710 (95% interval 0.629 to 0.791), so the hazard falls with tenure; scale 22.6.
- Median 13.5 months, S(12) = 0.53, 10th-percentile survival time 73 months (past the data; scenario only).
- Exponential rate 0.0497 per month, which equals 213 events over total time at risk.

Business uses: how fast new followers go inactive after a campaign, expected lifetime value horizon of a client, time before a scheduled-post queue empties.

Report: the family and why (AIC table), shape with interval and its reading, median and S(t) at fixed times, and the observed range next to every extrapolated figure.
