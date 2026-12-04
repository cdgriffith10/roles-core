---
name: generalization
description: The ML statistical cycle (training data -> ERM/loss-likelihood bridge -> generalization risk estimation -> future prediction): bias-variance, learning curves, distribution shift taxonomy, and prediction intervals (conformal prediction).
---

Read alongside `~/.claude/roles/ml/skills/evaluation/SKILL.md` whenever diagnosing why a model fails to generalize, choosing a loss function, handling distribution shift, or quoting prediction intervals for future cases.

- **Frame the full ML cycle explicitly:**
  1. **Training data** $\mathcal{D}_{\text{train}}$ drawn from $P_{\text{train}}(X, Y)$ (check IID vs grouped/temporal dependence first).
  2. **ML fit (Empirical Risk Minimization):** pick hypothesis class $\mathcal{H}$ and loss $L(y, \hat{y})$ to minimize empirical risk $\hat{R}(\hat{f}) + \lambda \Omega(\hat{f})$.
  3. **Statistical evaluation of generalization risk:** estimate true risk $R(\hat{f}) = \mathbb{E}_{(X,Y) \sim P_{\text{future}}}[L(Y, \hat{f}(X))]$ on held-out data that mirrors $P_{\text{future}}$ — with a confidence interval, never a point score alone.
  4. **Prediction on future data:** output $\hat{y}$ with calibrated uncertainty (probability calibration or prediction interval) and a drift trigger that says when $P_{\text{future}} \neq P_{\text{train}}$.
- **Loss $\leftrightarrow$ Probabilistic Likelihood bridge (choose the loss from the target's noise model):**
  - Squared error (MSE) $\leftrightarrow$ Gaussian $Y \mid X \sim \mathcal{N}(\hat{f}(X), \sigma^2)$ (targets conditional mean; sensitive to outliers).
  - Absolute error (MAE / L1) $\leftrightarrow$ Laplace noise (targets conditional median; robust to heavy tails).
  - Pinball / quantile loss $\leftrightarrow$ conditional quantile $q_\tau(Y \mid X)$ (use directly for asymmetric costs or quantile intervals).
  - Binary / categorical cross-entropy (log loss) $\leftrightarrow$ Bernoulli / Categorical MLE (proper scoring rule; preserves calibrated probabilities).
  - Poisson / Tweedie deviance $\leftrightarrow$ count or zero-inflated positive targets.
- **Diagnose error with learning curves before climbing model families:** plot training and validation error across increasing training sizes ($20\%, 40\%, 60\%, 80\%, 100\%$).
  - Both train and val error high and close $\to$ **high bias (underfitting)**: add informative features, reduce regularization, or climb to a more flexible family.
  - Train error low, val error much higher with gap closing slowly $\to$ **high variance (overfitting)**: add data, strengthen regularization, simplify features, or ensemble.
  - Both curves plateau far above zero with irreducible noise $\to$ **label noise or missing inputs**: more model complexity will not fix it; inspect the 30 worst errors and name the missing signal.
- **Classify distribution shift before acting on a shift warning** (from `evaluation`'s adversarial classifier):
  - **Covariate shift** ($P(X)$ changed, $P(Y \mid X)$ unchanged): check feature PSI/KS drift; consider importance weighting $P_{\text{test}}(x)/P_{\text{train}}(x)$ or retraining on recent coverage.
  - **Label / prior shift** ($P(Y)$ changed, $P(X \mid Y)$ unchanged): adjust predicted log-odds by the shift in class base rates without full refitting.
  - **Concept drift** ($P(Y \mid X)$ itself changed): old training labels are stale — retrain on recent windows, weight recent rows higher, or trigger a scheduled retrain policy.
- **Prediction uncertainty for future single cases (distribution-free conformal prediction):**
  - For regression on exchangeable/IID rows, use **split conformal prediction** on a separate calibration split $\mathcal{D}_{\text{cal}}$ of size $n_{\text{cal}}$: compute nonconformity scores $s_i = |y_i - \hat{f}(x_i)|$ (or normalized by predicted spread $\hat{\sigma}(x_i)$ for heteroscedastic data), take the $\lceil (n_{\text{cal}} + 1)(1 - \alpha)\rceil / n_{\text{cal}}$ quantile $\hat{q}$, and output $[\hat{f}(x_{\text{new}}) - \hat{q},\; \hat{f}(x_{\text{new}}) + \hat{q}]$.
  - Check empirical coverage on the sealed test set (and across slices); note that conformal coverage guarantees require **exchangeability** (if time drift breaks exchangeability, use rolling/weighted conformal windows and check time-ordered backtest coverage).

Done when the report states the loss-likelihood match, the bias-variance diagnosis from learning curves, any shift class detected, and the empirical coverage of prediction intervals or calibration on held-out data.
