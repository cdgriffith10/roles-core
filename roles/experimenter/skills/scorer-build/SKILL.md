---
name: scorer-build
description: Build and validate a scorer, the code, rule or judge model that turns one answer into a score, before any test uses it.
---

Work in this order; the checker and receipt.py refuse a step out of place. `check_scorer.py --help` gives the file formats, floors and caps.

1. Choose the scorer apart from the test material: each can be wrong alone. Give the scorer its own file, set and receipt.
2. Estimate the class mix of real answers from pilot answers before you write the set. 10 of 50 pilot cells held the right value beside a distractor; the first set gave that pattern 3 of 222 rows. The mix becomes `class_weights` in bars.json.
3. Write bars.json before the first check.
4. Size the set from the power arithmetic. The checker gates each class on the 95% upper bound of its error rate. Under a 10% bar, 0 errors need 29 rows, 1 needs 46 and 2 need 61. The old 10-row cell with 1 error allowed passed a scorer that errs on 20% of answers 38 times in 100. The weighted overall gate splits its 5% across the classes, so plan 44 clean rows per class for five classes. Rows from one `case` share their luck: write 29 cases per class.
5. Label from known truth. Plant cases with the answer known, and check each gold answer against its source first; 2 of 17 scorers surveyed had a wrong reference. Where a study needs people's labels, Drake and James each get a login and both label (Drake, 2026-11-27; label-session/DESIGN.md in the line-test-redesign experiment). Otherwise real answers go to the panel: two or more labeler models vote on the question, answer, gold and distractors alone, a unanimous vote sets the label, and a split row leaves the gates. Register it before the first check: `python3 receipt.py panel panel.json`. A match with an older scorer proves nothing: the om port matched its source on 329 of 329 rows and copied its strictness.
6. Have an agent that never saw the scorer write the holdout. Seal it before the scorer version it judges reaches the ledger: `python3 receipt.py seal --holdout holdout.jsonl`. After a failed holdout, seal a new one before the edit.
7. Write two broken copies of the scorer, one strict and one lenient, each in its own file, before you run it.
8. Put the guard line from receipt.py's docstring atop the scorer and each local module it imports.
9. Run the checker. Exit 0 prints a receipt; after any other exit no test uses the scorer. Paste the output and the receipt into plan.md.
   `python3 ~/.claude/roles/experimenter/skills/scorer-build/check_scorer.py --labeled set.jsonl --scorer scorer.py:score --mutant strict=strict.py:score --mutant lenient=lenient.py:score --pin scorer.py=<sha256> --bars bars.json --ledger <dir>/scorer_ledger.jsonl --holdout holdout.jsonl`
10. Amend before you edit the scorer, a mutant, the set or bars.json: write the change, the reason and the value you expect, run `python3 receipt.py amend amendment.txt`, edit, then rerun the checker. An edit that comes first marks the next check `order_slip` and it fails. After results exist, also rescore each arm and report old and new scores side by side.
11. The run scores through `receipt.load(ledger, receipt_sha)`, the entry point the check certified.

Around the run:

- Put two anchor arms in the run: one with the full information, one with none, each against its gate in bars.json. When an anchor misses, read each failed anchor answer before any verdict and treat the scorer as the first suspect. The readout names which failed: scorer, material or arm.
- After the pilot, send a sample of each arm's answers to the panel, add `arm` to the rows and rerun the checker. An arm that writes more loses more under a rule scorer.
- Run the A/A in model-trials line 13 before you trust a difference. For a judge, score the same answers twice and report the share that flip.
- Log three states per cell: a score, a 0 for a timeout or refusal, and not measured for a scorer crash, an empty input or a lost cell (model-trials line 12).
- Test the code that reads the score (gate, verdict rule, readout) with planted scores. Two of Drake's analyzers misread a sound score.
- Shadow a replacement scorer first: it runs beside the old one and decides nothing until the checker passes and you have read each row where the two disagree. Name in plan.md who reads the disagreements and by what date.
- The scorer feeds the one primary metric of experiment-design line 9. line-test's C-against-B gate leaves the scorer untested.
- Name what stayed unseen: forms with no rows, skipped classes, split panel rows, gold you could not check.
