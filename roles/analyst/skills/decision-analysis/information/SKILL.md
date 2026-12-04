---
name: decision-analysis-information
description: What learning more is worth. Expected value of perfect information (EVPI), of sample information (EVSI), and the newsvendor forecast case with scipy.
---

Use this when Drake asks: is it worth running a test, buying data or waiting for the forecast, what is the most I should pay to know this, how much does a sharper estimate help?

- EVPI is the expected value with a free, perfect answer, minus the best expected value without it. Compute it as `sum over states of p(state) * best payoff in that state`, then subtract `max over options of expected payoff`. It is a ceiling: no test, survey or forecast is worth more.
- EVSI is the value of an imperfect test. Roll the tree with the test in it (trees sub-skill), ignoring the test's price, and subtract the best value without the test. EVSI never exceeds EVPI. Compare the test's price with EVSI, and learn first only when EVSI is larger.
- Compute EVPI before EVSI. If EVPI is small next to the stakes, stop; no test can be worth running. If EVPI is large, price the real tests against it.
- A test's accuracy comes from two numbers: `P(positive | good state)` and `P(positive | bad state)`. If the two are close, the test says little and EVSI will come out near zero. Source both from past runs or from Drake's range.
- For a continuous uncertainty, compute the best expected payoff with `scipy.integrate.quad(lambda d: payoff(Q, d) * stats.norm.pdf(d, mu, sd), mu - 8*sd, mu + 8*sd)[0]`, and the perfect-information payoff the same way with the best choice made per `d`. In the newsvendor it is `(p - c) * mu`. Confirm with 100,000 or more draws.
- For a normal demand and a critical-fractile order, EVPI has a closed form: `(cu + co) * sd * stats.norm.pdf(z)`, with `z = stats.norm.ppf(cu/(cu+co))`. It is linear in `sd`. A forecast that cuts `sd` by one third is worth one third of EVPI.
- The value shown is per decision. Multiply by the number of times Drake will make the decision (every client, every month) before comparing with a one-time cost.
- Information that cannot change the choice is worth zero, however interesting. Ask which result would make Drake pick another option; if none, skip the test.
- Delay is a cost. If waiting for data loses the window (an event date, a campaign slot), subtract that loss from the value of waiting.
- Show sensitivity on the test's accuracy: EVSI at the stated accuracy and at a weaker one, since claimed accuracy tends to be optimistic.

Worked case (ISYE 3103, Newsvendor Summer notes, lemonade example, inputs as printed): demand Normal(100, 30) pints, buy at $0.25, sell at $0.75, leftover sells at $0.10. Computed: underage cost 0.50, overage cost 0.15, critical fractile 0.769, z = 0.736, order 122.1 pints, expected profit 44.07. With perfect knowledge of demand the profit is 0.50 x 100 = 50.00. EVPI = 5.93; the closed form gives 5.93 and a 400,000-draw simulation 5.93 (50.03 minus 44.10 on its draws, within noise). A forecast that cut the standard deviation to 20 would raise expected profit to 46.05, a gain of 1.98 (one third of EVPI); to 10, a gain of 3.95. Ordering the mean (100 pints) instead of 122.1 earns 42.22.

Computed example, the trees sub-skill's campaign (cost 30, returns 100 or 10, prior 0.4): best plan without information is launch, 16.0. Perfect information on the outcome: 0.4 x 70 + 0.6 x 0 = 28.0, so EVPI = 12.0. The pilot's EVSI is 17.4 + 2 - 16 = 3.4, which is 28% of EVPI. Pay up to 3.4 for it.

Business uses: whether a paid audience survey beats launching a client campaign blind, whether a platform should buy a data source to improve matches, whether a consulting firm should scope a project before pricing it.

Report: the choice without information and its value, EVPI, each candidate test with its accuracy, EVSI and price, the number of decisions it covers, and the verdict (learn first or decide now).
