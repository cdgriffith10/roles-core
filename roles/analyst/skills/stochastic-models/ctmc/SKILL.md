---
name: stochastic-models-ctmc
description: Continuous-time Markov chains with exponential holding times. Rate diagrams, the generator matrix, balance equations, birth-death systems with lost or abandoning customers, and transient probabilities.
---

Use this when Drake asks: what share of time is the system full, down or idle? How many requests get turned away? What happens when customers give up? How fast does the system settle after a start or an outage?

- State what X(t) counts (jobs in system, machines down). Draw each move with its rate: arrivals at lambda, a busy server finishing at mu, a customer abandoning at theta. Rates add when events compete, so the system leaves state n at the sum of its outgoing rates.
- Build the generator G from the diagram: G[i, j] is the rate from i to j, and each diagonal entry makes its row sum to 0.
- Long-run shares pi solve pi G = 0 with entries summing to 1: `np.linalg.lstsq(np.vstack([G.T, np.ones(n)]), np.r_[np.zeros(n), 1], rcond=None)[0]`. For a birth-death chain, balance the cut between n and n + 1: lambda_n × pi_n = mu_(n+1) × pi_(n+1).
- With c servers and k lines in all, the death rate out of state n is min(n, c) × mu, plus (n − c) × theta for waiting customers who abandon.
- Loss: when all k lines are busy, arrivals are blocked. The fraction lost is pi_k (Poisson arrivals see time averages). Served throughput is lambda × (1 − pi_k), and Little's law gives W = L / throughput.
- Transient: `scipy.linalg.expm(G * t)` gives P(t). Row i of the result is the distribution at time t from state i. Compare with pi to see how long the system takes to settle.
- Mean time to reach a state, such as full: keep the generator rows and columns of the states outside the target and solve `np.linalg.solve(-Q, np.ones(m))`.
- Exponential holding times are an assumption. Check the CV of repair, call or service durations; a CV near 1 supports it, and a CV well off 1 means simulate.
- Trap: an arrival rate above total service capacity does not break this model when lines are finite. It gives a large pi_k, which reads as a capacity finding.
- Check: the pi values sum to 1, and arrival rate into each cut equals departure rate.

Worked case (ISYE 3232, Jim Dai textbook, Example 5.8; inputs as printed): two agents, 3 phone lines, lambda = 2 calls per minute, mean call 4 minutes, so mu = 1/4 per agent. Balance gives pi = (1, 8, 32, 128) / 169 as printed. Both agents busy: pi2 + pi3 = 0.947. All lines full: pi3 = 0.757. Confirmed with the numpy solve.

Course variant (Example 5.3 inputs: mean call 5 minutes, patience mean 10 minutes for waiting callers, so the 3 to 2 rate becomes 2/5 + 1/10; results computed here): without abandonment pi3 = 0.804 and W = 7.05 minutes for calls that get a line. With abandonment pi3 = 0.766, 3.8% of arrivals give up from the queue, and W = 5.82 minutes. Starting empty (no abandonment), state 3 holds 0.799 at 5 minutes against 0.804 long-run, and the mean time to first reach full is 1.66 minutes.

The same chain models a client's account manager pool with a cap on open threads, a posting tool where a worker pool drops jobs above a queue limit, and a matching platform's live chat with a limit on concurrent sessions.

Report: states and rates with their source, pi, blocked and abandoned fractions, throughput, mean time in system, and the exponential check.
