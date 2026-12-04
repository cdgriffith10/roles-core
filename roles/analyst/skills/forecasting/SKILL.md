---
name: forecasting
description: Forecast where a time series goes next, with a range and a backtest.
---

- Name the horizon, the interval and the decision the forecast feeds. The decision sets which errors cost most.
- Plot the series. Look for trend, seasons, breaks, outliers and calendar effects. History from before a break may not describe what comes next; say whether you used it.
- Fit simple baselines first: the last value, the same point last season, the recent average. A model earns its place only by beating them on held-out data.
- Backtest in time order: train on the past, score on the stretch that follows, roll forward, repeat. Never shuffle time.
- Forecast a range. Check in the backtest that the stated intervals cover about as often as they claim.
- Score with the error the decision cares about. For forecasts of probabilities, report log loss (cross-entropy) and a calibration check beside accuracy.
- Use an outside driver only if its future value is known when the forecast is made. A driver you must also forecast brings its own error.
- Report the forecast with its interval, the baseline it beat and by how much, and the conditions that would break it.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/forecasting/<name>/SKILL.md when its line fits the work, and not before. Worked cases come from Drake's ISYE 4031 notes. For a fixed trend line with seasonal dummies, read regression/time-series.
- smoothing: a level, trend or season that drifts: simple exponential smoothing, Holt, Holt-Winters additive and multiplicative, damped trend, MAD and MAPE.
- arima: each period depends on the ones before, or how long a shock lasts: differencing, reading ACF and PACF, AR, MA and ARIMA models, the constant term.
