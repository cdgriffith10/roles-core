---
name: parameter-estimation
description: Statistical inference (data -> parameters): estimating unknown parameters (mu, sigma, p, lambda) via Method of Moments (MoM) and Maximum Likelihood (MLE), standard errors, Fisher information, Delta method, likelihood-ratio tests, and confidence intervals.
---

Statistics reasons backward from observed data to statements about unknown parameters $\theta$ (e.g., $\mu, \sigma^2, p, \lambda$): is $\theta = 0$, how far from $0$, and what interval covers it.

- Name the target parameter $\theta$, the assumed family (from `probability-models`), and whether **IID** holds before choosing an estimator. When IID fails (clustering, autocorrelation, censoring, selection), naive standard errors understate uncertainty — use clustered/block bootstrap, sandwich (robust) SEs, or a likelihood that models the dependence/censoring.
- **Method of Moments (MoM):** equate sample moments $\hat{m}_k = \frac{1}{n}\sum X_i^k$ to theoretical moments $g_k(\theta)$ and solve for $\hat{\theta}_{\text{MoM}}$. Fast, closed-form, good as a sanity check and starting point for numerical MLE, but generally less efficient (higher variance) than MLE and can fall outside valid parameter bounds.
  - Gaussian: $\hat{\mu} = \bar{X}$, $\hat{\sigma}^2_{\text{MoM}} = \frac{1}{n}\sum (X_i - \bar{X})^2$ (note: unbiased sample variance divides by $n - 1$, `ddof=1`).
  - Gamma (shape $k$, scale $\theta$): $\hat{k} = \bar{X}^2 / s^2$, $\hat{\theta} = s^2 / \bar{X}$.
  - Beta on $(0, 1)$: $\hat{\alpha} = \bar{X}\left(\frac{\bar{X}(1-\bar{X})}{s^2} - 1\right)$, $\hat{\beta} = (1-\bar{X})\left(\frac{\bar{X}(1-\bar{X})}{s^2} - 1\right)$ when $s^2 < \bar{X}(1-\bar{X})$.
- **Maximum Likelihood Estimation (MLE):** maximize the log-likelihood $\ell(\theta) = \sum_{i=1}^n \log f(x_i; \theta)$ (under IID) via closed form or `scipy.optimize.minimize` on $-\ell(\theta)$ initialized at $\hat{\theta}_{\text{MoM}}$.
  - Check optimizer convergence (`res.success`), verify the solution is not on a boundary, and check the Hessian is negative-definite at $\hat{\theta}_{\text{MLE}}$.
  - Invariance: the MLE of $g(\theta)$ is $g(\hat{\theta}_{\text{MLE}})$.
  - Asymptotic variance comes from observed **Fisher information** $I(\hat{\theta}) = -\ell''(\hat{\theta})$, giving $\text{SE}(\hat{\theta}) \approx I(\hat{\theta})^{-1/2}$ (square root of diagonal of inverse Hessian).
- **Functions of parameters (Delta method vs bootstrap):** for a smooth derived quantity $g(\hat{\theta})$ (e.g., cost ratio $w$, odds ratio, lift), approximate $\text{Var}(g(\hat{\theta})) \approx \nabla g(\hat{\theta})^\top \hat{\Sigma} \nabla g(\hat{\theta})$, or prefer nonparametric/parametric bootstrap (`scipy.stats.bootstrap`, BCa, $\ge 10{,}000$ resamples) when $n$ is small or $g$ is nonlinear/bounded.
- **Confidence intervals and hypothesis tests (the trinity):**
  - Prefer **profile likelihood** or **bootstrap (BCa)** intervals over symmetric Wald intervals ($\hat{\theta} \pm z_{\alpha/2}\text{SE}$) whenever $n$ is small, $\theta$ is near a boundary ($p$ near $0$ or $1$), or the log-likelihood is skewed.
  - For nested models ($H_0: \theta \in \Theta_0$ vs full $\Theta$), use the **Likelihood Ratio Test**: $\Lambda = 2(\ell(\hat{\theta}_{\text{full}}) - \ell(\hat{\theta}_0)) \approx \chi^2_{\text{df}}$ (verify regularity conditions; boundary nulls need mixture $\chi^2$ or bootstrap).
  - Report point estimate, interval, estimator method (MoM/MLE/bootstrap), $n$, and IID check before any p-value.
- **Evaluate estimator quality:** check finite-sample bias (e.g., Gaussian MLE $\hat{\sigma}^2$ has bias $-\sigma^2/n$), consistency as $n$ grows, and sensitivity to outliers (compare MLE against trimmed mean / median / Huber M-estimator if heavy tails appear).

Done when the report names the target parameter(s), verifies IID, reports $\hat{\theta}$ with its CI and SE method (and MoM vs MLE check when fitting a parametric family), and shows goodness-of-fit diagnostics confirming the assumed likelihood is not misspecified.
