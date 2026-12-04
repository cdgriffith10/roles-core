---
name: change-points-search
description: Finding unknown breaks in a finished series. Penalized and binary segmentation with the ruptures library, the penalty path, and intervals for break dates by resampling.
---

Use this when Drake asks: did the level move at some point, how many times, and where, when no date is known in advance?

- Use `ruptures`. Cost model `l2` finds changes in mean, `rbf` changes in distribution, `ar` changes in an autoregressive pattern. Pick the model from what can shift (level, spread, relationship) before fitting.
- Exact and fast with a penalty: `rpt.Pelt(model='l2', min_size=5).fit(y).predict(pen=P)`. When Drake names the number of breaks, use `rpt.Binseg(model='l2').fit(y).predict(n_bkps=2)` or `rpt.Dynp(...)`, which is exact.
- The returned list holds the end index of each segment, and its last entry is len(y). Subtract that last entry when counting breaks.
- Scale for the penalty: with `l2` and noise SD s, a BIC-like penalty is `2 * s**2 * log(n)`. Estimate s from the first differences, `np.std(np.diff(y)) / np.sqrt(2)`, which ignores level shifts. Run the penalty at 0.5, 1, 3 and 10 times that, and report how the breaks move.
- A break that survives a tenfold range of penalty is solid. One that appears only at the lowest penalty is a candidate.
- Set `min_size` to the shortest stretch Drake would call a regime, such as 4 weeks. Without it, a single outlier becomes two breaks.
- `Window` search needs a width tuned to the data and can return breaks that Pelt and Binseg do not; use it only to cross-check.
- Break-date interval: fit segment means, resample the residuals, add them back to the fit, redo the search 300 or more times, and take the 2.5 and 97.5 percentiles of each break index. A narrow interval means a sharp shift; a wide one means gradual change.
- Residuals with autocorrelation need the `ar` model or prewhitening, or the search over-splits.
- Outliers and missing periods distort `l2`. Remove or fill documented ones and say how many.

Worked case (computed example, seed 11, 150 weeks, noise SD 5, level 50 for weeks 1 to 60, 65 for 61 to 110, 58 for 111 to 150):
- Pelt at 0.5, 1 and 3 times the BIC-like penalty returns breaks at 60 and 113.
- At 10 times it keeps only 60 and loses the smaller 7-point shift.
- Binseg and Dynp with two breaks return 60 and 115.
- Residual resampling gives intervals of 60 to 60 for the first break (a 15-point shift, sharp) and 105 to 115 for the second.

Business uses: when a client's follower growth changed pace, when response rates on a matching platform shifted, a step in monthly consulting leads.

Report: model and min_size, the penalty path with breaks at each value, final breaks with date intervals and segment means, and the check of each against the raw plot.
