---
name: regression-time-series
description: Regression on data in time order. Trend lines, seasonal dummies, growth rates, and the Durbin-Watson check for errors that carry over.
---

Use this when the rows are periods (days, weeks, quarters) and Drake asks for the trend, the seasonal pattern or the growth rate. For forecasts that adapt as new periods arrive, read the forecasting skill and its sub-skills.

- Number the periods t = 1, 2, ... and plot the series before choosing a trend: none (a constant), a line, or a quadratic. Use the lowest order the plot supports.
- Seasons: L seasons need L − 1 dummies (11 for months, 3 for quarters, 6 for weekdays). Each coefficient is that season's shift from the baseline season after the trend is removed. `y ~ t + C(quarter)` does it.
- Seasonal swings that grow as the level grows: transform y first (square root, fourth root or log), then fit trend and dummies. Swings of constant size need no transform.
- Growth curve: fit ln(y) = a0 + a1 × t. The growth rate per period is e^a1 − 1. Give it as a percent with its interval, taken from a1's interval through the same formula.
- Errors that carry over: residuals in time order often follow each other, which makes the standard errors too small and the intervals too narrow. Check with Durbin-Watson (`statsmodels.stats.stattools.durbin_watson`):
  - d near 2 means no carryover; d well under 2 means positive carryover; d well over 2 means negative.
  - For positive carryover, compare d with the table bounds for n and k: below dL reject independence, above dU do not, between them the test is inconclusive. For negative carryover apply the same rule to 4 − d.
  - If the test rejects, add what is missing (a season, a lagged driver), or refit with autocorrelated errors (`statsmodels.tsa.arima.model.ARIMA` with `exog`, or `GLSAR`), or use HAC standard errors (`fit.get_robustcov_results('HAC', maxlags=...)`).
- Two series that both trend correlate whatever their link. The parent skill's rule holds here: fit on period-to-period changes as well.
- A trend line forecasts only as far as the trend persists. Hold out the latest stretch and score on it, and give a prediction interval for each future period.

Worked cases (ISYE 4031, numbers as printed in the lectures):
- Example 6.5, calculator sales, n = 24, linear trend: d = 1.68 against dL = 1.27 and dU = 1.45. d is above dU, so no positive carryover, and 4 − d = 2.32 clears the bound too.
- Example 6.9, Western Steakhouse openings: ln(openings) on year gives a1 = 0.2569, so openings grow by e^0.2569 − 1 = 29.3% a year. (The lecture slide prints 29.39%; the exponent gives 29.29%.)

The same shapes answer: is follower growth a steady percent per month, does engagement run higher on weekends after the trend is removed, did bookings rise beyond the usual seasonal lift.

Report: the trend form and why, each season's shift, the growth rate with its interval, the Durbin-Watson value and verdict, and the held-out error.
