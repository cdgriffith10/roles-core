# Threshold from error costs

Read when a classifier's two errors cost different amounts and you must pick the cut: a gate that approves or denies, a fraud flag, a triage rule.

- Write the costs as a 2x2 table first. With correct decisions at 0, a false positive at `c_FP` and a false negative at `c_FN`, predict positive when `p >= c_FP / (c_FP + c_FN)`. The full form is `(c_FP - c_TN) / (c_FP - c_TN + c_FN - c_TP)`. It needs each error to cost more than the matching correct call, or the denominator can hit zero.
- For a gate where a wrong approve costs `w` times a wrong deny: deny when `P(bad) >= 1 / (1 + w)`. At w = 0.5, 1, 2, 4, 8 the cut is 0.667, 0.5, 0.333, 0.2, 0.111. Nothing is searched or tuned; the cut follows from w. Report the rule at each w in the frozen range and name the flip weight, the w where the verdict changes; no single w is the headline (Drake, 2026-12-01).
- The rule holds only when `p` is calibrated. Check with a reliability plot on validation rows; recalibrate with `CalibratedClassifierCV` (isotonic above about 1,000 rows, sigmoid below) before applying the cut.
- Fit and compare models on log loss or the Brier score (`log_loss`, `brier_score_loss`). Neither depends on w, so the model does not have to be refit when the costs change.
- The costs define the loss. Measure them (minutes, dollars, rework) or take them from Drake, freeze them before the run, and never fit them against the loss they define: an optimizer would move them to whatever value makes the loss smallest.
- A high w makes "deny nearly everything" the correct answer under the formula. If that is not acceptable, add a cap on the wrong-deny rate as a separate constraint and report both.
- Capped error (Neyman-Pearson): to hold one error rate at most `alpha` with probability at least `1 - delta`, sort the held-out scores of that class and cut at the k-th, where k is the smallest value with `binom.sf(k - 1, n, 1 - alpha) <= delta`. It needs `n >= log(delta) / log(1 - alpha)` held-out rows of that class: 59 for alpha = delta = 0.05 (k = 59 at n = 59, 99 at n = 100, 196 at n = 200). Scores must be continuous and the held-out rows independent of the training rows.
- If one error's cost changes with the situation (a deny costs more on the second rewrite round than the first), one threshold is wrong for some rows. Split by situation and give each its own cost table.

Sources, checked 2026-12-01:
- Threshold formula: Elkan, "The Foundations of Cost-Sensitive Learning", IJCAI 2001, https://ijcai.org/proceedings/2001/0133.pdf. The paper's text confirms a threshold derived from the cost matrix and the condition on costs; its formula glyphs do not extract, so the formula above is as quoted from Elkan in arXiv 2207.09196 and arXiv 1505.04637.
- Capped error: Tong, Xia, Wang and Feng, "Neyman-Pearson classification: parametrics and sample size requirement", JMLR 21, 2020, arXiv 1802.02557 (Proposition 1 and the sample size of 59), restating the umbrella algorithm of Science Advances 4(2), 2018 (that paper was not opened).
- Needs source: the 1,000-row guide for isotonic against sigmoid is scikit-learn's rule of thumb, not checked here.
