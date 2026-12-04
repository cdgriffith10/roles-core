---
name: regression
description: Correlation, trends and regression. How much one measure moves with others, and whether a trend is real.
---

- Name the outcome, the drivers and the unit of one row before you fit anything.
- Scatter each driver against the outcome. A correlation summarizes a straight line; a curve, two clusters or one outlier can fake it or hide it.
- Start with one driver and a straight line. Add a driver only to answer a named question, such as a confounder Drake raised.
- Two series that both grow over time correlate whether or not they are linked. For data over time, fit on period-to-period changes too, and check the residuals for leftover pattern over time.
- Effects can lag. Choose the lag for a reason, and say how many lags you tried.
- The same goes for any other choice among versions of a predictor: a mean, a max, a power mean, a transform, a specification. Pick among them on held-out data or by cross-validation, not by in-sample R², and report how many you tried. Self-MoA compared 7 quality summaries by in-sample R² and picked Centered-1/K-Norm with K=2 for all three datasets (Table 5); on MATH that pick lowered R² from 0.760 to 0.720.
- Plot the residuals against the fitted values and against time. A pattern means the model misses something.
- To predict, hold out the latest stretch of data and score the model on it.
- Report the slope in the data's units, with its interval, before R².
- When predictors come in different units, also z-score them (subtract the mean, divide by the SD) and report the standardized coefficients beside the raw-unit slopes. Standardized coefficients put predictors on one scale; the raw slopes still say "one unit of X buys Y units of the outcome". Standardizing changes neither p nor R². Effect size stays first.
- For several datasets or fits, give one table, one row per fit: each coefficient ± SE, then R², then n, p last.
- Regression shows association. Name the confounders you could not rule out, and say what data or experiment would show cause.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/regression/<name>/SKILL.md when its line fits the work, and not before. Worked cases come from Drake's ISYE 4031 notes.
- intervals: is a driver real, and what range to quote: slope test and interval, overall F, r², the range for an average against the range for one new case.
- categories: a driver is a label (location, platform, format, client, weekday): dummy variables, the baseline, comparing two groups, slopes that differ by group.
- curves-interactions: returns that flatten or peak, one driver's effect depending on another, spread that grows with the level: squared terms, the peak, interaction terms, transforming y.
- diagnostics: before quoting an interval, or when one row may drive the result: residual checks, leverage, studentized residuals, Cook's distance.
- selection: many candidate drivers, wrong-sign coefficients, drivers that overlap: VIF, adjusted R², Mallows Cp, AIC and BIC, stepwise, ridge and lasso.
- time-series: rows are periods: trend lines, seasonal dummies, growth rate per period, Durbin-Watson.
