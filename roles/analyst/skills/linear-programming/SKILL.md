---
name: linear-programming
description: Find the best allocation of limited resources. Linear and integer programs.
---

- Write the model in words and show Drake before you solve: the decisions (what you choose), the objective (what you maximize or minimize) and the constraints (what limits you).
- Give every number in the model a source: the data, Drake, or an assumption you name.
- Check that the model is linear: doubling a decision should double its cost and its effect. If returns shrink, model them in pieces or say the answer overstates. If decisions come in whole units, make them integers.
- Solve with a solver, never by trying candidate plans by hand.
- Distrust a surprising answer. An optimum that piles everything on one option most often means a missing constraint; ask Drake what stops that in real life.
- Treat infeasible or unbounded as a modeling error, and show Drake the constraint that caused it.
- Report the plan, the objective value, which constraints bind, and what one more unit of each binding resource is worth (its shadow price). Then say how far each input can move before the plan changes.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/linear-programming/<name>/SKILL.md when its line fits the work, and not before. Worked cases come from Drake's ISYE 3133 notes.
- sensitivity: what is one more unit worth, how far can an input move: shadow prices, reduced costs, ranges checked by re-solving.
- integer: whole units, yes-or-no choices, setup fees, if-then rules: integer and binary variables, fixed charges, big-M, milp.
- network: shipping, routing, bottlenecks: transportation and transshipment, minimum-cost flow, shortest path, max flow and min cut.
- piecewise: returns that shrink or grow, volume discounts, tiered rates: piecewise-linear profit or cost as an LP or with binaries.
