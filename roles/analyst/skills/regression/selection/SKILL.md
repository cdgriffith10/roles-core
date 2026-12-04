---
name: regression-selection
description: Which drivers to keep when there are many. Overlapping drivers (multicollinearity, VIF), adjusted R², Mallows Cp, AIC and BIC, stepwise, ridge and lasso.
---

Use this when Drake hands over many candidate drivers, when coefficients carry the wrong sign, or when the model as a whole is significant and no single driver is.

Overlapping drivers first:

- Signs of overlap: a significant overall F with insignificant t values, a coefficient whose sign contradicts the scatter, coefficients that swing when a driver enters or leaves.
- Measure it. Pairwise correlation of 0.9 or more between two drivers is severe. The variance inflation factor for driver j is 1 / (1 − R²j), where R²j comes from regressing driver j on the others (`statsmodels.stats.outliers_influence.variance_inflation_factor`). Above 10 is severe; take care above 4.
- Overlap inflates the standard errors of the overlapping coefficients. Predictions inside the data stay sound. So it matters when Drake wants each driver's own effect and matters little for a forecast.
- Remedies, in the order to try them: combine the overlapping drivers into one (a sum, a ratio, an index), drop the one with less meaning for the question, gather data where they move apart, or shrink with ridge.

Choosing among models with k drivers out of p candidates:

- R² rises with each added driver and cannot choose. Adjusted R² and the standard error s penalize the count; the model with the largest adjusted R² has the smallest s.
- Mallows Cp = SSE_k / s²_full − (n − 2(k+1)). Prefer a small Cp at or below k+1; that says the smaller model shows no sign of bias from the drivers it left out.
- AIC = n ln(SSE/n) + 2(k+1) and BIC = n ln(SSE/n) + (k+1) ln n. Smaller is better. BIC penalizes each driver more and picks smaller models. Compare them only across fits to the same rows.
- With few candidates, fit all 2^p subsets and list the best two or three of each size. With many, use stepwise as a search aid (the course enters forward at p = 0.10 and removes backward at p = 0.20) and treat its output as candidates.
- Any search over subsets makes the survivor's p-values and intervals too optimistic. Judge the final candidates by cross-validated or held-out error, and report how many models the search visited.
- Keep lower-order terms: an interaction keeps both parents, a square keeps the linear term.
- Shrinkage: standardize the drivers, then ridge (`sklearn.linear_model.RidgeCV`) pulls overlapping coefficients toward each other, and lasso (`LassoCV`) sets some to zero. Both trade interpretable intervals for steadier predictions. When prediction is the whole job, hand off to the ml role.
- Do not predict for a combination of driver values outside the region the data covers, even when each value alone is in range.

Worked case (ISYE 4031, Sales Representatives, n = 25, p = 8 candidates, numbers as printed): the five-driver model with time in territory, market potential, advertising, market share and change in share has SSE = 3,516,890 against s²_full = 201,624, giving Cp = 4.44. That is under k+1 = 6, so five drivers do the work of eight.

The same question arises with a dozen post features (length, hour, hashtags, format, hook type) and a few hundred posts.

Report: the candidates considered, the count of models searched, the two or three finalists with adjusted R², Cp or AIC and held-out error in one table, the largest VIF in the chosen model, and what was combined or dropped for overlap.
