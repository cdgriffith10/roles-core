---
name: tabular
description: Rows and columns with a target. Linear models, gradient boosting and the features that feed them.
---

- Climb: the baseline, then regularized logistic or ridge, then gradient boosting. With a few hundred rows, expect to stop at linear.
- Start boosting with scikit-learn's `HistGradientBoostingClassifier` or `HistGradientBoostingRegressor`, which take missing values. Use CatBoost when categoricals with many levels carry the signal. LightGBM and XGBoost are installed too.
- Define a yes/no label over a fixed window after the prediction moment, and leave out rows whose window hasn't closed. When those rows matter, read ~/.claude/roles/analyst/skills/survival/SKILL.md.
- Spend effort on features before tuning: counts, rates, ratios, recency and rolling aggregates, each built from data complete at the prediction moment.
- Encode by family. Linear: scale numerics, one-hot categoricals. Trees: leave numerics raw, pass categoricals natively. Many levels: target encoding fit out of fold, since in-fold encoding leaks the target.
- Keep the entity ID as the split's group key, and out of the features.
- Boosting takes missing values as they are. For linear, impute and add a was-missing column, because the gap can carry signal.
- Tune learning rate and tree count together with early stopping on validation rows, then leaf size and depth. Set the trial budget before you start.
- Keep test rows at the natural class rate. Try class weights before resampling. Both distort probabilities, so recalibrate on held-out rows when the decision uses them.
- Trees predict inside the range of targets they saw. A target with a trend needs differencing or a linear term.
- Explain with permutation importance on held-out rows, or SHAP. Impurity importance favors columns with many distinct values, and correlated features split credit, so group them. Importance describes the model; for cause, read ~/.claude/roles/analyst/skills/causal-inference/SKILL.md.

Done when the evaluation table has baseline, linear and boosting rows, and the top features survived the leak check.
