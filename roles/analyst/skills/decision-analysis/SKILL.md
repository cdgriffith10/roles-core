---
name: decision-analysis
description: Choose between options under uncertainty. Decision trees, expected value, sensitivity and the value of information.
---

- Name the decision, the options and the measure that scores an outcome. Doing nothing and waiting for more data count as options.
- List the uncertainties between the choice and the outcome. Lay out the tree or table: each option, each way the world can go, each outcome.
- Give every probability and payoff a source: the data, Drake, or a named assumption. Where data is thin, take a range from Drake, never a single guess.
- Compute each option's expected value and spread, and show the worst case beside the expected. If one outcome would hurt more than its size suggests, ask Drake how much risk to bear.
- Swing each input across its range and find the ones that flip the choice. Report their break-even values; those are what Drake should watch.
- Price information: the most it is worth to learn the top uncertainty before choosing. When that beats the cost of learning it, recommend learning first.
- For choices made in stages, solve from the last stage back to the first.
- Keep separate goals separate and show the trade-off between them. Blend them into one score only with weights Drake gives, and test how far the weights can move before the choice changes.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/decision-analysis/<name>/SKILL.md when its line fits the work, and not before.
- trees: a choice made in stages, or a test before a launch: decision and chance nodes, rollback, Bayes flips, stop-or-go after a result.
- sensitivity: how wrong an estimate can be before the answer changes: tornado swings, break-even values, probability sweeps, two-way grids.
- information: whether to test, survey or wait: EVPI, EVSI, the newsvendor forecast case, the ceiling on what a test is worth.
- risk: one bad outcome would hurt more than its size: exponential utility, certainty equivalent, risk tolerance, percentile and CVaR.
- criteria: several goals that cannot share one unit: Pareto filter, weighted scores, weight sweeps, random weights, budget caps.
- curves: a yes/no rule judged when the cost ratio of its two errors is uncertain: loss across a range of ratios, approve-all and deny-all lines, flip points, net benefit, cost curves, minimax regret.
