---
name: partial-pooling
description: Estimates for many groups when some groups have little data. Rates, averages or effects per group, and rankings of them.
---

- Raw rates put the smallest groups at both ends of any ranking by chance alone. Before you rank or flag groups, plot each group's estimate against its size.
- Fit a multilevel model. It pulls each group's estimate toward the overall level, harder when the group is small or noisy. Report how much the groups differ beyond noise.
- Show raw and pooled estimates side by side, with how far each moved. A large move marks a group the data can't judge yet.
- Add group-level predictors so each group is pulled toward similar groups instead of the grand mean.
- Model counts against exposure, the time or volume each group had, with a likelihood that fits the outcome: counts, shares or durations.
- Groups that nest or cross get a level each. Leaving a level out understates the uncertainty.
- Rank with intervals, and say which groups the data can tell apart. Often only the few at each end separate from the middle.
- Check the pooling: hold out part of each group's data and compare how well raw and pooled estimates predict it.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/partial-pooling/<name>/SKILL.md when its line fits the work, and not before.
- empirical-bayes: rates per group such as clicks, replies, conversions with uneven trials: beta-binomial prior, shrunk rates, group intervals.
- multilevel: averages per group, how much spread sits between groups, nested levels, group-level predictors: MixedLM, ICC, variance components.
- bayesian: counts against exposure, few groups, or intervals that must carry prior uncertainty: PyMC hierarchical model, convergence checks, prior and posterior predictive checks.
- ranking: which groups are top or bottom, and whether the pooling helped: rank intervals, P(top k), pairwise odds, holdout comparison.
