# Selective labels

Read when the outcome is seen for only one side of a past decision: approved tickets get built and denied ones do not, granted loans show repayment and refused ones show nothing.

- Name the gap before you score anything. Rows with outcomes were chosen by the old rule, so they are not a random sample. On them alone you cannot measure the wrong-deny rate, the share of bad items, or how a looser rule would do.
- What survives: the cost of each observed event (what one wrong approve cost, in minutes or dollars) is still measurable from approved rows.
- The fix is randomization at decision time. Approve a small random share of the items the rule would deny, and log the probability each item had of being approved (its propensity) at that moment. A propensity written later from memory does not count.
- Estimate with inverse propensity weights: weight each observed outcome by (probability the new rule takes that action) / (logged propensity), and average over all n rows. For "how many denied items were good", that is the count of good ones among the randomly approved, divided by the propensity.
- The estimate is unbiased only if every action the new rule might take had a propensity above zero in the log. A rule that was deterministic when the data was logged supports no such estimate.
- Small propensities give huge weights and a variance that can be unbounded. Report an interval, and if you clip weights say so, because clipping trades variance for bias.
- Size the audit by the interval you need, since the random share buys few rows. Example: 1,000 items, the rule denies 400, 5% of denials are approved at random, so 20 outcomes. If 6 of 20 are good, the estimate is 120 good items among the 400 denied (30%), with a 95% Clopper-Pearson interval of 12% to 54%, or 48 to 217 items. At 30 of 100 the interval is 21% to 40%.
- The audit has a price: each randomly approved item is one the rule judged bad. State that cost beside the estimate.
- Without randomization, the fallbacks are weaker: compare decision-makers who differ in leniency on similar cases (the "contraction" method), or label a random sample by hand. Say which you used.

Done when the report states which quantities come from all rows and which from the random audit, the audit share, the propensity log's path, n in the audit, and an interval on each audited rate.

Sources, checked 2026-12-01:
- Definition: "The Selective Labels Problem: Evaluating Algorithmic Predictions in the Presence of Unobservables", KDD 2017 (abstract page read, full text not opened). The paper is about evaluating a model against human decision-makers and proposes contraction.
- Estimator, support condition and variance: "Counterfactual Reasoning and Learning Systems", JMLR 14, 2013, arXiv 1209.2355, sections 4.3 and 4.4; "Counterfactual Risk Minimization", arXiv 1502.02362, equation 1.
- Random approval of rejected cases: arXiv 2606.18479 (abstract only: 2% to 5% exploration was enough in its experiments to expose the feedback loop); arXiv 1909.06108 (a lender's random-approval sample of 1,967 loans, described as costly).
- The 5% in the example is a choice, not a sourced rate. No source read here ties a rate to a logged propensity.
