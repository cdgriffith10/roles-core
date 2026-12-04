---
name: simulation
description: Monte Carlo and discrete-event simulation for processes with randomness that no formula covers.
---

- Use a formula when one fits (the stochastic-models skill). Simulate when randomness and interactions leave the formula wrong or missing.
- Sketch the process for Drake before you code: what moves through it, the events, the random inputs, and the output that answers the question.
- Draw each random input from the data where you have it, by resampling the observed values or by fitting a distribution you checked against them. Where you have no data, name the assumption and try a range.
- Validate first: simulate today's setup and compare its output with what the data shows. Explore changes once they match.
- Fix the seed, and run replications until the answer stops moving. Report the spread across runs.
- Compare scenarios on the same random draws, so the difference comes from the change and not from noise.
- Report the distribution, with the bad tail (90th or 95th percentile) beside the mean. Then say which assumption moves the answer most.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/simulation/<name>/SKILL.md when its line fits the work, and not before.
- monte-carlo: one decision or forecast with uncertain inputs, no waiting: draws needed, correlated inputs, which input drives the answer, paired comparison of policies.
- discrete-event: things wait for a limited resource (queues, servers, lost or abandoning requests): simpy model, validation against a formula, Little's law.
- inputs: choosing the random inputs: resampling against fitting, chi-square and KS goodness of fit, inverse-transform draws, mixtures.
- arrivals: building the arrival stream: Poisson process, splitting and merging, rates that change by hour (thinning), testing for bursts.
- output-analysis: reading the results: replications and intervals, warm-up, batch means, comparing scenarios on common random numbers.
