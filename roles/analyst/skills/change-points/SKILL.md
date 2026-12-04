---
name: change-points
description: Whether a series shifted, when, and how. Shifts in level, trend, spread or seasonality.
---

- Remove known seasonality and partial periods first, so a calendar effect or an incomplete last period doesn't read as a break.
- Decide before fitting what can shift (level, trend, spread) and how hard to penalize extra breaks. Report how the breaks move as the penalty changes.
- Check the measurement before the process. A new definition, a new source, a logging gap or a backfill can make a clean break.
- Autocorrelation makes noise look like shifts. Model it, or confirm the break on data thinned until neighbors are near independent.
- Put an interval on each break date. A gradual change has no single date; say so when the interval is wide.
- Check whether a break holds within each segment or comes from a change in mix. A shift in which units make up the series moves the total with nothing changed inside any unit.
- Plot the series with the breaks drawn on it, and check each against the raw data.
- A break date shows when something changed. List what happened near it, check that each candidate came first, and hand the question of why to the causal-inference skill.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/change-points/<name>/SKILL.md when its line fits the work, and not before.
- control-charts: watching a series as it arrives, how soon will we notice: Shewhart, CUSUM, EWMA, false-alarm rate.
- spc: setting up process control: X-bar and R, individuals, p and u charts, run rules, capability (Cp, Cpk).
- search: did it shift, how many times, and where, with no date in mind: ruptures (Pelt, Binseg, Dynp), penalty path, break-date intervals.
- known-date: did a launch or change on a known date move the series: segmented regression, Chow test, supremum-F, CUSUM of residuals.
