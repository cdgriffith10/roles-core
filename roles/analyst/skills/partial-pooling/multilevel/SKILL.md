---
name: partial-pooling-multilevel
description: Mixed-effects models for averages, with group variance, intraclass correlation, nested levels and group-level predictors, fitted with statsmodels MixedLM.
---

Use this when you ask: how much of the spread in engagement comes from the client, how much from the agency, and how much from the post? Does team size explain why agencies differ?

- The method fits a numeric outcome measured on many rows inside groups. Each group gets an offset; the offsets come from a normal distribution whose variance the model estimates.
- Random intercept: `smf.mixedlm("y ~ 1", d, groups=d.g).fit(reml=True)`. Read `m.cov_re` (group variance τ²) and `m.scale` (row variance σ²).
- Intraclass correlation = τ²/(τ² + σ²): the share of variance that sits between groups. Under 0.05, the group label adds little; over 0.3, ignoring groups will wreck the standard errors.
- A group's pooled mean is the grand mean plus w × (raw mean − grand mean), with w = τ²/(τ² + σ²/n). `m.random_effects[g]` returns the fitted offset; the formula matches it to four decimals.
- Group-level predictor: put it in the fixed part (`y ~ size`) when it takes one value per group. Count the number of groups, not rows, when you judge its p-value; 6 agencies carry little information however many posts they own.
- Nested levels (clients inside agencies): `smf.mixedlm("y ~ size", d, groups="agency", re_formula="1", vc_formula={"client": "0+C(client)"})`. Print `m.cov_re` for the top level and `m.vcomp` for the nested one.
- Leaving a level out understates the uncertainty of anything that varies at that level. Give each grouping its own term.
- Fewer than about 5 groups gives a poor variance estimate; treat the groups as fixed dummies (regression categories sub-skill) instead.
- A singular fit, with a group variance at 0, means the data cannot separate groups from noise. Report it and do not read a group ranking from it.
- For counts or yes/no outcomes use the empirical-bayes or bayesian sub-skills; MixedLM assumes normal errors.

Worked case (computed example, simulated):
- 25 clients with 3 to 39 posts each, true group SD 3, row SD 8.
- The fit gives grand mean 47.4, group SD 2.5, row SD 7.46, ICC 0.101.
- The client with 3 posts has raw mean 42.9 and pooled 46.3 (weight 0.25).
- The client with 37 posts has raw 47.2 and pooled 47.2 (weight 0.81).
- Nested case: 6 agencies of 8 clients, team size slope 3.38 (interval 1.08 to 5.68), agency variance 16.0, client variance 6.2, row variance 37.2.

The same shape answers: how much of reach differs by client versus platform, how much reply rate differs by city versus message template, how much of project margin differs by consultant versus client.

Report: the variance split with ICC, the number of groups at each level, the group-level slopes with intervals, and the pooled-versus-raw movement of the smallest groups.
