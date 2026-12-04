---
name: regression-diagnostics
description: Whether a fit can be trusted. Residual checks for the four error assumptions, and rows that are outliers, high-leverage or influential.
---

Use this before quoting an interval or a p-value from a fit, and whenever one row might be driving the result.

The intervals assume errors that average zero, have constant spread, are roughly normal, and are independent. Check each on the residuals:

- Shape: plot residuals against fitted values and against each driver. A curve means the form is wrong; read the curves-interactions sub-skill.
- Constant spread: the plot should be a level band. A fan that widens with the fitted value calls for a transform of y (square root, fourth root, log) or robust standard errors (`fit.get_robustcov_results('HC3')`).
- Normality: a normal probability plot of the residuals, plus Anderson-Darling (`scipy.stats.anderson`, or `statsmodels.stats.diagnostic.normal_ad` for a p-value). A small p rejects normality. It matters most for prediction intervals and small n; with a large n the slope's interval holds up without it.
- Independence: for rows in time order, plot residuals against time and run Durbin-Watson; read the time-series sub-skill.

Three separate questions about single rows, all from `fit.get_influence()` with k drivers and n rows:

- Unusual in x (leverage, `hat_matrix_diag`): flag a row above 2(k+1)/n. The leverages sum to k+1.
- Unusual in y (studentized residual): flag |internal| above 2. For the deleted version (`resid_studentized_external`), compare with the t distribution on n − k − 2 degrees of freedom: past the 0.005 tail point is strong evidence, past the 0.025 point some evidence.
- Changes the answer (Cook's distance, `cooks_distance`): above 1 is the working flag. The finer test compares it with the F distribution on (k+1, n − (k+1)): above the median, the row is influential; below the 20th percentile, it is not. A row can have high leverage and little influence when it sits on the line the others draw.
- For each flagged row, find out what it is before doing anything. Refit without it and report both fits side by side. Drop a row only for a stated reason: a recording error, or a unit outside the population the question is about.
- Fits compared across different row sets cannot be ranked by AIC or R². Compare coefficients and held-out error.

Worked cases (ISYE 4031, numbers as printed in the lectures):
- Example 5.2, QHIC: yearly upkeep spend against home value. Anderson-Darling p = 0.511, so normality holds, yet the residuals fan out as home value rises. Passing one check says nothing about the others.
- Hospital labor (Table 5.5, n = 17, k = 3): monthly labor hours against X-ray exposures, bed days and length of stay. Leverage cutoff 2(4)/17 = 0.47; hospitals 15, 16 and 17 exceed it (0.68, 0.79, 0.86). Hospital 17 has a studentized residual of −1.79, under the outlier flag, and a Cook's distance of 5.03. A large hospital that fits its own pattern can steer the whole line while looking unremarkable in y.

The same checks apply when one viral post, one large client or one holiday week sits in the data.

Report: which of the four checks passed, the flagged rows by name with leverage, residual and Cook's distance, and the fit with and without them.
