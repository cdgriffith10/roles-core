---
name: stochastic-models
description: Queues, waiting, capacity and arrivals, and Markov chains for systems that move between states.
---

- Name the system. For a queue: the arrivals, the service, the number of servers, the capacity and the order served. For a chain: the states and the moves between them.
- Check each assumption against the data before you use a formula. Poisson arrivals: gaps between arrivals look exponential, and counts per interval have a variance near their mean. Markov: the next state depends on the current state alone. Steady rates: arrivals don't drift through the day or week. Say which assumptions fail.
- Compute utilization (arrival rate over total service rate) first. At 1 or above, the queue grows without end. As it nears 1, waits grow much faster than the load; plot that curve, since it is often the finding.
- Cross-check with Little's law: the average number in the system equals the arrival rate times the average time spent in it. It holds with almost no assumptions.
- For a Markov chain, estimate the transition matrix from observed moves. Report the long-run share in each state and the expected time to reach the states Drake cares about.
- When an assumption fails and the answer depends on it, switch to the simulation skill.
- Report in the units Drake uses.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/stochastic-models/<name>/SKILL.md when its line fits the work, and not before. Worked cases come from Drake's ISYE 3232 notes and textbook.
- arrivals: are arrivals random enough for a formula, or split and merged streams: dispersion and gap tests, thinning, superposition, time-varying rates.
- queues: how long the wait is, how many servers: M/M/1, M/M/c Erlang C, M/G/1, Kingman, staffing to a wait target.
- markov-chains: where do cases end up, state shares, time to won or lost: transition matrix estimates, stationary shares, absorbing chains.
- ctmc: system full, down or turning people away, customers give up: rate diagrams, generator matrix, balance equations, loss and abandonment, transient probabilities.
