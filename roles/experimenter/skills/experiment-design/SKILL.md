---
name: experiment-design
description: Design a test where Drake picks the arms: the decision, arms, unit, metric, sample size, run order and verdict rule, all fixed before the first run.
---

- Start from the decision: what Drake does differently under each result. If no result would change the choice, say the test isn't worth running. decision-analysis prices a test against its cost.
- Name the arms: a control, which is today's way, and one change per treatment arm. Two changes in one arm leave the cause unknown. To test several factors at once, use a factorial design (pyDOE3); a fractional one aliases some interactions, so it assumes those are small.
- Pick the unit of randomization, the thing that gets an arm: a task, a post, a person, a day. Analyze at that unit; many measurements of one unit count as one.
- Pick one primary metric, and the minimum effect worth acting on in its units: the smallest gain that pays for the switch. Guardrail metrics such as cost, latency or complaints can veto an arm but never crown one.
- Size the test to detect the minimum effect with 80 percent power. Use statsmodels' power functions, in standardized units (Cohen's d or h), for a simple design; for anything else, simulate the whole analysis. Take the noise from an A/A run or past data. With neither, run a pilot and leave it out of the verdict.
- Cut noise by design before you add samples: pair or block on what varies most (the same tasks in every arm, the same day, the same account), and adjust for a pre-period covariate (**CUPED**) when one exists: $Y_{\text{cuped}} = Y - \theta (X - \bar{X})$ with $\theta = \widehat{\text{Cov}}(Y, X) / \widehat{\text{Var}}(X)$ pooled across arms (never fit per-arm $\theta$, and $X$ must be measured strictly before assignment so the treatment cannot touch it; variance drops by factor $1 - r_{XY}^2$).
- Randomize assignment and order from a logged seed, and interleave the arms in time.
- Write the stopping rule: a fixed sample, or looks at set points against a sequential bound such as O'Brien-Fleming. Peeking without one inflates false positives.
- Write the verdict rule in words and in code: which result gives SHIP, KEEP CONTROL or INCONCLUSIVE, and which arm takes a tie (the cheaper one, or today's).
- Run a pre-mortem: list the three likeliest ways the result could mislead (carryover, novelty, drift, contamination, a broken split), and add a check for each.
- Write plan.md with all of the above and the expected cost, then hash it. A plan changed after that is a new experiment.
