---
name: regression-categories
description: Group labels as drivers. Dummy variables for location, platform, client, weekday or season, the baseline choice, and comparing two groups.
---

Use this when a driver is a label instead of a number: store location, platform, post format, client, plan tier, weekday, quarter.

- A label with a levels needs a − 1 dummies, each 1 for its level and 0 otherwise. The level with all dummies at 0 is the baseline. In a formula write `C(location, Treatment(reference='Street'))` and statsmodels builds them.
- With a numeric driver in the model, each dummy's coefficient is that group's shift in y from the baseline at the same x. The lines run parallel: one slope, a separate intercept per group.
- The baseline decides which comparisons the output tests. Each printed p-value compares one group with the baseline. Two non-baseline groups get no p-value from that fit.
- To compare two non-baseline groups, either refit with one of them as the baseline, or test the difference of their coefficients with `fit.t_test("A - B = 0")`, where A and B are the two coefficient names copied from `fit.params.index`. Both routes give the same difference, standard error and p-value.
- Pick the baseline for the question: the control, the current practice, or the largest group. A baseline with few rows makes every comparison noisy.
- Do the groups differ in slope too? Add the interaction (`y ~ x * C(group)`). Each interaction coefficient is that group's change in slope from the baseline. Parallel lines are an assumption until this term has been checked.
- Count rows per group before fitting. A group with a handful of rows gets a wide interval; with many small groups, read the partial-pooling skill.
- Never code a label as 1, 2, 3 in one column. That claims the groups are evenly spaced along a line.
- A group difference here is an association. Stores, clients or platforms differ in ways the model has not seen; read the causal-inference skill before saying a label caused the gap.
- Seasons and weekdays are labels too: L seasons need L − 1 dummies. The time-series sub-skill covers that case.

Worked case (ISYE 4031, Example 4.15, Electronics World): y is store sales in $ thousands, x is households nearby in thousands, and location is Street, Mall or Downtown.
- Two locations, Street as baseline, 10 stores: sales = 17.36 + 0.851 × households + 29.22 × Mall. At equal households a mall store sells about $29,200 more than a street store (p = 0.0012). Rechecked in statsmodels on 2026-11-11.
- Three locations, Street as baseline (as printed in the lecture): Mall +28.37 (p = 0.00005), Downtown +6.86 (p = 0.178). Downtown and Street are not distinguishable. Mall against Downtown is 28.37 − 6.86 = 21.51, and this fit prints no test for it.
- Refit with Downtown as baseline: Mall +21.51 (p = 0.0003), Street −6.86 (p = 0.178). Same model, same fitted values, and now the Mall against Downtown question has its p-value.

The same shape answers: does a reel outperform a carousel at equal follower count, does one client's audience respond more at equal spend, does Tuesday differ from Saturday at equal posting volume.

Report: the baseline and why, each group's shift with its interval, rows per group, and whether the slopes were tested for equality.
