---
name: decision-analysis-risk
description: Choosing under risk attitude. Expected utility with an exponential utility, certainty equivalent and risk premium, tail measures (percentile, CVaR) and the mean-versus-tail trade-off.
---

Use this when Drake asks: should I take the bigger-but-riskier option, how much expected profit would I give up to avoid a bad outcome, what is a risky plan worth as a sure amount, how bad is the bad tail?

- Expected value fits when Drake can repeat the choice many times and survive the worst run. Use this sub-skill when one bad result is costly (a lost client, a month of cash), or when Drake says the downside matters more than the average.
- Exponential utility is the working model: `U(x) = 1 - np.exp(-x / R)`, with `R` the risk tolerance in dollars. Large `R` approaches expected value; small `R` fears loss.
- Expected utility of an option is `sum(p_i * U(x_i))`, or `U(profits).mean()` over simulated outcomes. The certainty equivalent (CE) maps it back: `CE = -R * np.log(1 - EU)`. The risk premium is expected value minus CE. Rank options by CE; it is in dollars.
- Get `R` from Drake with a lottery question: "what sure amount equals a 50/50 chance of $X or $0?" Solve with `scipy.optimize.brentq` for the `R` that matches their answer. Test two or three such questions and check that the `R` values agree.
- Report the `R` at which the choice flips (`brentq` on CE difference). Drake then judges whether their `R` sits above or below it, which is easier than naming `R` outright.
- If Drake cannot pick `R`, show the answer at three values of `R` and name the one where the choice flips.
- Tail measures need no utility. Value at risk: `np.percentile(profit, 5)`. Conditional value at risk (CVaR): the mean of outcomes at or below that percentile, `profit[profit <= q5].mean()`. Quote them beside the mean.
- Plot or tabulate mean against CVaR for each choice. Options below and to the left of another (lower mean, lower CVaR) drop out; the rest are the trade-off Drake chooses from.
- Count only outcomes the option controls. A loss from a market move that hits every option alike changes none of the rankings.
- Utility curves assume one measure in dollars. For several goals, use the criteria sub-skill.

Worked case (ISYE 3103, Newsvendor Summer notes, lemonade inputs as printed: demand Normal(100, 30), cost $0.25, price $0.75, salvage $0.10; the profit distributions are computed here, 500,000 draws): ordering Q = 80, 100, 122.1 and 150 pints gives mean profit 37.06, 42.23, 44.07 and 42.11. The 5th percentile is 20.97, 17.97, 14.66 and 10.47, and CVaR at 5% is 12.88, 9.88, 6.57 and 2.38. The notes' 122.1 maximizes the mean but sits at CVaR 6.57. With R = 30, CE peaks near Q = 109 (CE 39.9 against 39.4 at 122.1). A buyer with that tolerance orders about 13 pints fewer and gives up 0.62 of expected profit (43.45 against 44.07).

Computed example, campaigns in thousands of dollars: A pays 10 for sure; B pays 30 or -5 with equal chance, expected value 12.5. At R = 10, 20 and 50 the CE of B is 1.63, 5.66 and 9.50, so Drake takes A. At R = 1,000 the CE is 12.35, so B. The flip sits at R = 60.4. If Drake values a 50/50 chance of 10 or 0 at a sure 4, that implies R = 12.2, well under 60.4, so Drake takes A.

Business uses: a retainer client against a one-big-win campaign, a tier price that risks churn, a consulting fixed bid against hourly billing.

Report: the options with expected value, 5th percentile and CVaR, the risk tolerance used and where it came from, each option's CE at three values of `R`, the `R` at which the choice flips, and the verdict.
