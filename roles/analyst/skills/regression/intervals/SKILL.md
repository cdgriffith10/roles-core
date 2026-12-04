---
name: regression-intervals
description: How sure a fitted line is. Slope tests, the overall F-test, r², and the range for an average against the range for one new case.
---

Use this when Drake asks "is this driver real", "what will the average be at x", or "what will this one store, post or week do".

- Fit with `statsmodels.formula.api.ols` (`uv run --with statsmodels`). Read the slope, its standard error and its interval from the summary. Give the interval before the p-value.
- Slope test: t = slope / its standard error, with n − (k+1) degrees of freedom for k drivers. A 95% interval that excludes 0 gives the same verdict as p < 0.05.
- The intercept's test answers "is y zero when x is zero". It says nothing about whether x and y move together. Skip it unless x = 0 sits inside the data and Drake cares about that point.
- Overall F-test: are the slopes zero as a group. With one driver F equals t². With several, a large F beside small individual t values points to overlapping drivers; read the selection sub-skill.
- r² is the share of y's variation the line accounts for. With one driver, r carries the slope's sign. r² rises whenever a driver is added, so compare models by adjusted R² or held-out error.
- Two ranges answer two questions, and both come from `get_prediction(...).summary_frame()`:
  - The confidence interval (`mean_ci_*`) covers the average y across cases at that x.
  - The prediction interval (`obs_ci_*`) covers one new case. It is wider because one case carries its own noise on top of the line's uncertainty.
  - Quote the prediction interval when the decision rides on a single case: one store, one campaign, next week.
- Both ranges widen as x moves from the middle of the data. Outside the range of the observed x the line is a guess; say so and give the observed range.
- Small samples: these intervals assume roughly normal errors with constant spread. Check with the diagnostics sub-skill before quoting them, or bootstrap the rows.

Worked case (ISYE 4031, Natural Gas, n = 8): weekly fuel use against average hourly temperature. Fit: fuel = 15.84 − 0.128 × temp, slope interval [−0.171, −0.085], r² = 0.90, F = 53.7. At 40°F the estimate is 10.72 tons. The interval for the average week at 40°F is [10.13, 11.31]; for one week at 40°F it is [9.01, 12.43]. Rechecked in statsmodels on 2026-11-11.

Report: the slope in data units with its interval, the range for the question asked (average or single case, named), n, and the span of x the fit covers.
