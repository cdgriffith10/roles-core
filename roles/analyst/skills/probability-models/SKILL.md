---
name: probability-models
description: Generative probability modeling (model -> data): joint, marginal and conditional distributions, Bayes' rule, core parametric families (Gaussian, Binomial, Poisson, Exponential, Gamma, Beta), and IID vs dependence checks.
---

Probability reasons forward from a model or distribution to statements about data: $P(X, Y)$, $P(Y)$, $P(Y \mid X)$. Use this before estimation or simulation whenever you must specify how data is generated, combine uncertainties, or verify IID.

- State the sample space, random variables, and whether you are computing a **joint** $P(X, Y)$, **marginal** $P(Y) = \sum_x P(X=x, Y)$ (or integral), or **conditional** $P(Y \mid X) = P(X, Y) / P(X)$ statement. Never confuse $P(Y \mid X)$ with $P(X \mid Y)$ (base-rate fallacy); invert only via Bayes' rule $P(A \mid B) = P(B \mid A) P(A) / P(B)$ with an explicit prior $P(A)$.
- Check **IID (Independent and Identically Distributed)** explicitly on every dataset before invoking formulas that assume it:
  - **Independent?** Check for clustered units (multiple rows per user/repo/client/task), time autocorrelation (plot ACF / Durbin-Watson), or shared shocks (batch/day effects). If rows share a unit, IID fails — model at the unit level, cluster standard errors, or use a multilevel/block model.
  - **Identically distributed?** Check for time drift, regime breaks, selection/filtering, or mixtures of distinct subpopulations. If the distribution shifts across rows, stratify, model the covariates, or fit a mixture.
  - State the verdict in the report: `IID holds (checked ...)` or `IID violated by <mechanism> -> handled via <method>`.
- Match the parametric family to the data-generating mechanism, not convenience:
  - **Gaussian / Normal** $\mathcal{N}(\mu, \sigma^2)$ (and Multivariate Normal $\mathcal{N}(\boldsymbol{\mu}, \boldsymbol{\Sigma})$): unbounded continuous sums of many small independent effects. Check skewness, kurtosis, and QQ plot (`scipy.stats.probplot`) — heavy tails break Gaussian CIs and tail probabilities (switch to Student-$t$, lognormal, or nonparametric bootstrap).
  - **Bernoulli / Binomial** $\text{Bin}(n, p)$: fixed $n$ independent binary trials with constant $p$. If variance exceeds $np(1-p)$ (overdispersion), use Beta-Binomial.
  - **Poisson** $\text{Pois}(\lambda)$: independent counts over fixed exposure with $\text{Var}(X) \approx \mathbb{E}[X]$. If $\text{Var} > \text{Mean}$, switch to Negative Binomial.
  - **Exponential / Gamma / Weibull**: positive waiting times or durations (memoryless vs shape $\ne 1$).
  - **Beta** $\text{Beta}(\alpha, \beta)$: probabilities, rates, or proportions bounded in $(0, 1)$ (conjugate prior for Binomial).
- Decompose uncertainty cleanly using the **Law of Total Expectation** $\mathbb{E}[Y] = \mathbb{E}[\mathbb{E}[Y \mid X]]$ and **Law of Total Variance** $\text{Var}(Y) = \mathbb{E}[\text{Var}(Y \mid X)] + \text{Var}(\mathbb{E}[Y \mid X])$ (within-group noise + between-group variance — the exact decomposition behind `microlab`'s $w^2$ and $s^2$).
- Never assume independence to multiply probabilities $P(A \cap B) = P(A)P(B)$ without verifying correlation/mutual information first; check joint covariance or empirical contingency tables.

Done when the report states the generative family, the joint/marginal/conditional quantities computed, the explicit IID check and any violation fix, and a diagnostic comparing the model's implied distribution against the observed data (QQ plot, variance-to-mean ratio, or posterior predictive check).
