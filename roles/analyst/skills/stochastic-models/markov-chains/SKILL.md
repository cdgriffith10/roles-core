---
name: stochastic-models-markov-chains
description: Discrete-time Markov chains for systems that move between states each period. Estimating the transition matrix, long-run shares, and the absorption odds and expected time for funnels.
---

Use this when Drake asks: where does a customer, lead or account end up? What share of time is spent in each state? How long until a lead is won or lost? What does a state-to-state flow predict beyond one step?

- Pick states that cover everything and can be observed each period (week, month, visit). Row i of P holds the chance of moving from state i to each state, and each row sums to 1.
- Estimate P by counting: P[i, j] = moves from i to j divided by all moves out of i, including staying put. Build the counts with `pandas.crosstab(state_now, state_next)` on consecutive pairs per case.
- Test the Markov assumption: split the data by the previous state and compare rows. If the next state also depends on where the case was last period, add that to the state or say the chain is a rough guide.
- Long-run shares pi solve pi P = pi with entries summing to 1. In numpy: `np.linalg.lstsq(np.vstack([P.T - np.eye(n), np.ones(n)]), np.r_[np.zeros(n), 1], rcond=None)[0]`. Check by raising P to a high power: `np.linalg.matrix_power(P, 50)` has rows equal to pi.
- Long-run value per period is pi dotted with the reward per state (revenue, cost, messages).
- Absorbing chains (won, lost, churned never leave): order the matrix with transient states first, take Q (transient to transient) and R (transient to absorbing). N = inv(I − Q) holds the expected visits to each state. `N.sum(axis=1)` is the expected periods until absorption, and `N @ R` is the chance of each ending.
- Expected time to reach a target set from an ergodic chain: solve (I − Q) m = 1, where Q keeps only the rows and columns of states outside the target.
- Periods must match Drake's question. A weekly chain gives weekly answers, and powers of P give the distribution after k weeks.
- Trap: a state with few observed exits (fewer than 30) gives a shaky row. Say which rows rest on little data, and resample rows from a Dirichlet to show the spread in the answer.
- Trap: P estimated in a promotion week does not hold afterward. Estimate per regime if the rows drift.

Worked case (ISYE 3232, Jim Dai textbook, Example 3.8; inputs as printed, results computed here): weekly P = [[.9, .1], [.3, .7]] over employed and unemployed, net income $300 employed and −$100 unemployed. pi = (0.75 employed, 0.25 unemployed), so long-run income is $200 per week. The text's printed pi labels read the other way round, but $200 only works with 0.75 on employed. Mean time from unemployed to employed is 3.33 weeks.

Computed example (weekly counts invented for illustration): Lead row 600 stay, 150 to Engaged, 50 to Lost. Engaged row 300 stay, 100 to Proposal, 100 to Lost. Proposal row 150 stay, 100 won, 50 lost. Then a new lead is won with probability 0.25 and takes 6.62 weeks to resolve; an Engaged lead wins at 0.333 and takes 3.5 weeks; a Proposal wins at 0.667 in 2.0 weeks.

The same method follows clients through onboarding, active, at-risk and churned, matched users through message, reply, meeting and drop-off, and posts through draft, scheduled, published.

Report: the states and period, rows with their counts, pi or absorption odds with times, which rows rest on thin data, and the Markov check result.
