---
name: partial-pooling-bayesian
description: Full Bayesian hierarchical models in PyMC, for counts against exposure, few groups, and intervals that carry the uncertainty in the pooling.
---

Use this when you ask: how many comments per week should each client expect, given some were tracked for 2 weeks and some for 59? How wide is my range when I have only 8 groups?

- Reach for it when the outcome is counts against exposure, when groups number under about 20, or when you need the posterior for a ranking or a decision.
- Counts model in PyMC: `th = mu + s * z` with `z ~ Normal(0, 1)` per group (the non-centered form), `y ~ Poisson(exp(th) * exposure)`. Exposure is the time or volume the group had, so a rate stays a rate. Use `pm.NegativeBinomial` when counts spread wider than Poisson.
- Give the spread `s` a `HalfNormal` prior with a scale you can defend (0.5 on the log scale means a typical group sits about 1.65 times above or below the middle). State the priors in the report.
- Write the non-centered form by default. The centered form (`th ~ Normal(mu, s)`) produces divergences when groups are small.
- Sample with `pm.sample(1000, tune=1000, chains=4, target_accept=0.95)`. Require r_hat under 1.01, bulk ESS over 400 per parameter and zero divergences before reading anything. `az.summary` shows the first two; `idata.sample_stats["diverging"].sum()` the third.
- Prior check: run `pm.sample_prior_predictive` and compare to a plausible range of counts before fitting.
- Read group rates from `idata.posterior["th"]`, exponentiated. Report a mean and an interval for each group, with the raw rate beside it.
- Posterior predictive check: `pm.sample_posterior_predictive` and compare to the observed counts per group. Heavy misses point to the wrong likelihood.
- Try a second prior scale for `s` and report whether group rates move. With few groups they will.

Worked case (computed example, simulated):
- 20 clients tracked 2 to 59 weeks, true rate about 4 comments per week with log-scale SD 0.35.
- Fit: mu = 1.40 (SD 0.08), s = 0.33 (89% interval 0.24 to 0.43), r_hat 1.00, 0 divergences.
- A client with 4 weeks of data has raw 3.75, pooled 3.88, 90% interval 2.69 to 5.24 (true 4.54).
- A client with 59 weeks has raw 6.73, pooled 6.64, interval 6.08 to 7.19 (true 6.77).

The same shape answers: expected replies per week per posting-tool user with uneven history, expected bookings per month per city for a matching platform, expected hours per week per consulting client.

Report: the priors, the convergence numbers, group rates with intervals beside raw rates, and how the result moved under the second prior.
