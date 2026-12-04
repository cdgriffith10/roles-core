---
name: evaluation
description: Splits, baselines, metrics and leaks for any model that predicts. Read before the first fit.
---

- Split the way the model will meet new data: by time when it predicts the future, by group when one customer, document or site fills many rows. A random split fits only independent rows.
- Seal a test set. Tune on a validation set or cross-validation, and open the test set once, for the final model. Each extra look tunes to it, so count the looks and report them.
- Score a baseline on the same split first: the majority class, the mean, the last value, or the rule in use today.
- Choose the metric from what each error costs. For rare classes use PR-AUC, or precision at the number of cases someone can act on. Set the threshold from those costs on validation rows, or take the top k when capacity fixes the count. When the decision uses the probability itself, report log loss and a calibration plot.
- Hunt leaks. Compute each feature as of the prediction moment, so nothing written after the outcome gets in. Fit scalers, imputers, encoders, feature selection and resampling inside the training fold, with a scikit-learn `Pipeline`. Check for near-duplicate rows across the split. Treat a score that looks too good, or one feature that carries the model, as a leak until you trace it.
- Put an interval on each score: bootstrap the test rows, or repeat across seeds and folds. Compare models on the same rows with a paired interval. A gain whose interval covers zero, or that sits inside the spread between seeds, is unproven: keep the simpler model.
- Score the slices the decision cares about: segments, rare classes, the latest period. A good average can hide a slice that fails.
- Read at least 30 of the worst errors by hand. They show label mistakes, leaks and missing features.
- Train a classifier to tell training rows from the latest rows. If it wins easily, the data has shifted: find the features that moved before you trust the test score.
- Two files beside this one, read when the line fits: `cost-threshold.md` when the two errors cost different amounts and you must set the cut; `selective-labels.md` when outcomes exist for only one side of a past decision.

Done when one table shows the baseline first, then each model tried, with validation score and interval on the same rows, then the baseline and final model on the test set, plus the slices, the number of configurations tried and the test-set looks.
