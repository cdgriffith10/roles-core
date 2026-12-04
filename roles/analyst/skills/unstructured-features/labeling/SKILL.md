---
name: unstructured-features-labeling
description: Build and score a gold set for labels on text or media with scikit-learn cohen_kappa_score, classification_report, confusion_matrix and a bootstrap interval.
---

Use this when: how good are these labels? Do two labelers agree? How many rows must I hand-label? Is the labeler weak on one label?

- Draw the gold set at random from all rows, not from the easy or the recent ones. Stratify by label only when a label is rare, and record the weights.
- A gold set of 200 rows gives an accuracy interval about 7 points wide near 93%. For a rare label, count its rows: under about 30 gold rows the per-label numbers swing widely.
- Have two people label the same 50 to 100 rows without seeing each other's work, then call `cohen_kappa_score(a, b)`. Kappa corrects raw agreement for chance. Above 0.8 is strong, 0.6 to 0.8 is workable, under 0.6 means the label definitions need rewriting.
- Kappa falls when one label dominates, even at high raw agreement. Print raw agreement and kappa together, and the label counts.
- Score the labeler against the gold set with `classification_report(gold, pred, digits=3)`: precision, recall and F1 per label. Accuracy alone hides a weak label.
- `confusion_matrix(gold, pred, labels=[...])` shows which labels get mixed up. Rows are gold, columns are predicted. Fix the definitions of the mixed pair before changing the labeler.
- Put an interval on every score: resample the gold rows with replacement 2,000 times, recompute, and take the 2.5th and 97.5th percentiles with `np.percentile`.
- Freeze the gold set. Score each new prompt or model version on the same rows, and keep the rows out of any prompt examples.
- Re-score the gold set when the content changes (a new campaign, a new platform). A labeler good in April can drift by autumn.
- Keep a disagreement log: each row, both labels and the settled one. The settled labels refine the definitions.

Computed example (script scratchpad/sub/unstructured-features/label.py):
- 200 captions with labels promo, story, other, and two simulated labelers with built-in error.
- Labeler A against the gold labels: accuracy 0.930, bootstrap interval 0.890 to 0.965. Per label F1: other 0.938, promo 0.931, story 0.919.
- Raw agreement between A and B is 0.86 and kappa is 0.789, so the definitions are workable and could improve.
- Skew case: 100 posts, 95 ok and 5 bad, two raters agree on 95 posts. Raw agreement is 0.95 and kappa is 0.419.

Business uses: audit a model that tags client comments as complaint, praise or question; check two team members who tag leads; test a tagger for the posting tool.

Report: gold set size and how drawn, kappa with raw agreement, per-label precision and recall with intervals, the confusion pairs, and the labeler version.
