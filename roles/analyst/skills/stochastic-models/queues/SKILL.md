---
name: stochastic-models-queues
description: Waiting-time formulas for one queue. M/M/1, M/M/c with Erlang C, M/G/1 with Pollaczek-Khinchine, the Kingman approximation, and staffing to a wait target.
---

Use this when Drake asks: how long will a request wait with this many servers? How many people or workers keep the wait under a target? What does one more server buy? How much worse is a spread-out service time?

- Define lambda (arrivals per unit time), mean service time E[S] and servers c. Utilization is rho = lambda × E[S] / c. At 1 or above, no steady state exists.
- M/M/1: Wq = rho / (1 − rho) × E[S]. The wait climbs 9 for rho 0.9 against 4 for rho 0.8, so a small load cut near the limit buys a large drop.
- M/M/c: with a = lambda × E[S], the chance a new arrival waits is Erlang C = (a^c / c!) × (c / (c − a)) divided by (sum over k below c of a^k / k! plus that same term). Then Wq = ErlangC / (c × mu − lambda), with mu = 1 / E[S]. Code it with `math.factorial`; no library call is needed.
- M/G/1: Wq = lambda × E[S²] / (2 × (1 − rho)), where E[S²] = E[S]² × (1 + CV²). Service CV drives the wait. Measure it from logged service times.
- General approximation (Kingman): Wq is about (CVa² + CVs²) / 2 × rho / (1 − rho) × E[S] for one server. Use it when arrivals or service are not exponential. Use CVa from the arrival gaps, CVs from service times.
- Staffing: raise c until Wq or P(wait > t) meets the target. Wait falls faster than linearly when you add a server near saturation, then flattens.
- Little's law gives Lq = lambda × Wq and L = lambda × W. Use it to turn a time answer into a headcount of waiting items.
- Check the formula with `simpy` (Resource with c slots, exponential gaps). Run 200,000 time units and drop the first 2,000 customers as warm-up.
- Traps: service time must exclude the wait; tickets that reopen are new arrivals; abandonment makes the formulas overstate the wait (read the ctmc sub-skill).
- Check: wait vs rho curve across the plausible range of lambda, since demand is an estimate.

Worked case (ISYE 3232, Jim Dai textbook, Examples 2.3 and 2.4; inputs as printed, results computed here): arrivals every 3 minutes on average, service 2 minutes on average, both exponential. rho = 2/3 and Wq = 4 minutes. With constant gaps and service times Wq is 0. Cutting utilization from 0.9 to 0.8 moves rho / (1 − rho) from 9 to 4.

Computed example (checked in simpy): lambda 5 per hour, mean service 30 minutes, c = 3, so a = 2.5 and rho = 0.833. Erlang C = 0.702, Wq = 42.1 minutes, Lq = 3.51. Simulation gave Wq = 0.710 hours and P(wait) = 0.704. With c = 4, Erlang C = 0.320 and Wq = 6.4 minutes. M/G/1 at lambda 2 per hour and E[S] 0.4 hours (rho 0.8): service CV 0, 1 and 1.5 give Wq of 48, 96 and 156 minutes.

The same math sizes the people answering client messages, the workers draining a posting-tool job queue, and the consultants taking inbound calls.

Report: lambda, E[S] and service CV with their windows, c, rho, the model used, Wq and P(wait) with the staffing curve, and the assumption most likely to fail.
