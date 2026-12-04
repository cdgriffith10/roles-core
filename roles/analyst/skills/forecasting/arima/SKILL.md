---
name: forecasting-arima
description: Box-Jenkins ARIMA models. Differencing to a stable series, reading autocorrelation plots to pick the model, the constant term, and the forecast.
---

Use this when each period depends on the periods before it and smoothing leaves pattern in its errors, or when Drake asks how long a shock lasts.

- Stationary first. A stationary series wanders around a fixed level with steady spread. Plot the autocorrelation (`statsmodels.graphics.tsaplots.plot_acf`): cutting off or dying down fast means stationary; dying down slowly means it is not.
- If it is not, take first differences (each period minus the one before) and look again. A second difference is seldom needed. The number of differences is d.
- A spike is an autocorrelation more than 2 standard errors from zero; the plots draw that band.
- Read the pair of plots on the stationary series, autocorrelation (ACF) and partial autocorrelation (PACF, `plot_pacf`):
  - ACF cuts off after lag q, PACF dies down: moving average, MA(q).
  - ACF dies down, PACF cuts off after lag p: autoregressive, AR(p).
  - Both die down: ARMA(p, q); start at (1, 1).
  - Both cut off: fit the one that cuts off more sharply, or (1, 1), and compare.
- Constant term: after differencing, keep a constant only if the mean of the differenced series sits more than 2 standard errors from zero. A constant on a differenced series is a permanent drift.
- Fit with `statsmodels.tsa.arima.model.ARIMA(y, order=(p, d, q)).fit()`. Two conventions to check before writing an equation by hand:
  - The reported "const" or mean is the series mean. The equation's intercept is mean × (1 − the sum of the AR coefficients).
  - Software differs on the sign of MA coefficients. Confirm by reproducing one fitted value.
- Read plots to pick two or three candidates, then choose among them by AIC on the same rows and by the rolling backtest in the parent skill. The model's residuals should show no spikes (Ljung-Box, `acorr_ljungbox`).
- Forecasts come from `get_forecast(h)` with intervals from `.conf_int()`. An MA(q) forecast returns to the mean after q periods; a differenced model's interval keeps widening.
- A shock's life: under AR(1) with coefficient φ, the share left after k periods is φ^k. Under MA(q) it is gone after q periods.
- Seasonal series need seasonal differencing and seasonal terms (`seasonal_order`). Compare against Holt-Winters in the same backtest.

Worked cases (ISYE 4031, numbers as printed in the lectures):
- Example 9.6 and 9.7, paper towel sales, 120 weeks: the series is not stationary; first differences are. Their ACF cuts off after lag 1 and their PACF dies down, so ARIMA(0, 1, 1). The mean of the differences is 0.0054 with t = 0.05, so no constant.
- Example 9.8, viscosity readings, n = 95: ACF dies down fast, PACF cuts off after lag 2, so AR(2). Fitted coefficients 0.682 and −0.433 with mean 34.95; the equation's intercept is (1 − 0.682 + 0.433) × 34.95 = 26.25. Forecast for reading 96: 33.56.

Report: the differencing and why, the candidates with AIC and backtest error, the chosen model's equation, the forecast with intervals, and the residual check.
