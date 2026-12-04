---
name: decision-analysis-curves
description: Comparing yes/no rules when the cost ratio of the two errors is uncertain. Loss across a range of cost ratios, the approve-all and deny-all reference lines, flip points, net benefit, cost curves, minimax regret.
---

Use this when Drake asks: is this gate better than no gate, does the answer depend on how bad a wrong approve is, at what cost ratio does the winner change, is one fixed weight driving the verdict?

- Never report a rule's score at one cost ratio alone. Plot it across the range Drake thinks plausible, fixed before the run, and mark the ratio in use.
- Loss per 100 items: `L(w) = 100 * (p*w*a + (1-p)*b)`, with p the share of bad items, a the share of bad items wrongly approved, b the share of good items wrongly denied, w the cost of a wrong approve in units of a wrong deny. Each rule is a straight line in w.
- Draw two reference lines on every plot. Approve-all is `100*p*w`; deny-all is `100*(1-p)`. A rule that does not beat both at a given w adds nothing there.
- Report the flip points. The rule beats approve-all when `w > (1-p)*b / (p*(1-a))` and beats deny-all when `w < (1-p)*(1-b) / (p*a)`. Two rules cross where their lines meet; find it with `scipy.optimize.brentq` on the difference.
- A verdict that holds across the whole range needs no agreed w. A verdict that flips inside the range is a finding about w: say which value flips it and send the question of w to measurement.
- p matters as much as w. A balanced label set has a different p than live traffic, so recompute the lines at the live p before carrying a verdict over.
- Net benefit is the same picture in another unit, used in medicine: `TP/n - (FP/n) * pt/(1-pt)` plotted against the threshold probability pt, with "treat all" and "treat none" (zero) as the reference lines. Use it when the reader thinks in thresholds; pt maps to a cost ratio through `pt/(1-pt)`.
- Cost curves put class share and cost on one axis: x is `PC(+) = p(+)*C(-|+) / (p(+)*C(-|+) + p(-)*C(+|-))`, y is normalized expected cost, and each rule is the straight line from (0, FP rate) to (1, FN rate). Use them when both p and the costs are uncertain. The lower envelope of the lines shows which rule to use where.
- If Drake must commit to one rule without settling w, offer minimax regret: for each w in the range, regret is the rule's loss minus the best rule's loss at that w; pick the rule whose largest regret is smallest. It depends on which rules are in the set, so adding a rule can change the pick.
- A cap on how many items can be approved is a constraint, not a cost. Solve it as a small linear program and read the cap's shadow price: the change in the best objective per extra slot, valid only while the same constraints stay binding. State the sign convention.

Computed example (no course file covers this): p = 0.3, a gate with a = 0.2 and b = 0.15. Per 100 items, at w = 0.5, 1, 2, 4, 8, 12 the gate scores 13.5, 16.5, 22.5, 34.5, 58.5, 82.5; approve-all scores 15, 30, 60, 120, 240, 360; deny-all scores 70 throughout. The gate beats approve-all above w = 0.4375 and beats deny-all below w = 9.92. Its verdict "better than no gate" holds from 0.44 to 9.9 and does not rest on w = 4.

Business uses: judging a ticket or PR gate against no gate, a lead-scoring cut for a client, a fraud or spam flag where the cost of a miss is argued.

Report: the range of w and who set it, the plot or table with both reference lines, each flip point, the p used and where it came from, and the rule chosen with the reason (holds across the range, lowest loss at the measured w, or smallest worst regret).

Sources, checked 2026-12-01:
- Net benefit: "Decision curve analysis: a novel method for evaluating prediction models", Medical Decision Making 26(6), 2006, https://pmc.ncbi.nlm.nih.gov/articles/PMC2577036 (formula quoted there; the treat-all line's general form is derived from it).
- Cost curves: "Cost Curves: An Improved Method for Visualizing Classifier Performance", Machine Learning 65(1), 2006, definition of PC(+) and equation 6, read in the authors' PDF.
- Minimax regret: Savage, JASA 46, 1951, as described in "Regret (decision theory)" on Wikipedia; per-state formula as in arXiv 2203.01420.
- Shadow price and its valid range: CMU lecture notes, https://mat.tepper.cmu.edu/classes/QUANT/NOTES/chap8/node5.html.
- The loss line and its flip points are algebra on the formula above, checked by the computed example.
