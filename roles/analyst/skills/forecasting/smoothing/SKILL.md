---
name: forecasting-smoothing
description: Exponential smoothing. Forecasts that weight recent periods more, for a level, a level with trend, or a level with trend and seasons (Holt-Winters).
---

Use this when a series has a level, trend or season that drifts, so a fixed trend line fitted to all history would lag.

- Pick the form from the plot:
  - No trend, no season: simple exponential smoothing. The forecast for every future period is the last smoothed level.
  - Trend, no season: Holt's method. It smooths a level and a slope; the forecast h periods out is level + h × slope.
  - Trend and season: Holt-Winters. Use the additive form when the seasonal swing stays the same size, and the multiplicative form when the swing grows with the level.
- Each smoothing constant runs from 0 to 1. Near 0, the component barely moves and old data keeps its weight. Near 1, it chases the latest period. A fitted constant at 0 or 1 is a warning: the component is fixed or the series is close to a random walk, and a simpler form may do.
- Fit with `statsmodels.tsa.holtwinters.ExponentialSmoothing(y, trend='add', seasonal='add' or 'mul', seasonal_periods=L).fit()`. It chooses the constants by minimizing squared one-step errors.
- Starting values change the answer on short series. Seasonal forms need at least four full seasons of history. Say what the start was.
- A trend projected far ahead overshoots. For horizons past a season or two, use the damped trend (`damped_trend=True`).
- Intervals widen with the horizon. `statsmodels.tsa.exponential_smoothing.ets.ETSModel` gives prediction intervals through `get_prediction(...).summary_frame()`. Check their coverage in the backtest.
- Score with the error the decision cares about: mean absolute deviation in the data's units, mean squared error when large misses cost more, mean absolute percentage error to compare series of different size. Percentage error breaks when actuals sit near zero.
- Run the parent skill's baselines (last value, same point last season) through the same backtest. Smoothing earns its place by beating them.

Worked cases (ISYE 4031, numbers as printed in the lectures):
- Example 8.1 and 8.2, cod catch, no trend: the fitted constant is 0.034, so the level barely moves. Forecast for month 25: 354.5, with a 95% range of about 286 to 423.
- Example 8.3, thermostat sales: Holt with constants 0.2 for level and 0.1 for slope.
- Example 8.4, TRK-50 quarterly sales: additive Holt-Winters; fitted constants 0.376 for level, 0.376 for slope and near 0 for season, meaning the seasonal pattern is stable.

The same forms fit weekly leads, daily post reach with a weekday pattern, or monthly revenue with a year-end lift.

Report: the form chosen and why, the constants, the forecast with its interval per period, the backtest error beside the baseline's, and the history used.
