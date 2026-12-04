---
name: causal-inference-instruments
description: Instrumental variables and two-stage least squares. An outside push moves who takes the change, and you want its effect on those it moved.
---

Use this when you ask: does using the feature raise retention, when keen users pick it themselves? Did the email nudge, which was assigned at random, change spend through feature use?

- An instrument z must do three things: move the change d (relevance), touch the outcome y only through d (exclusion), and be unrelated to what else drives y (independence). A random nudge or a staggered rollout qualifies. A convenient column rarely does.
- Only relevance can be tested. Exclusion rests on an argument you write down and Drake can attack.
- Call: `IV2SLS(y, exog_const, d, z).fit(cov_type="robust")` from linearmodels (`from linearmodels.iv import IV2SLS`). Do not run the two stages by hand in OLS, since the second-stage errors are wrong.
- Read `r.first_stage.diagnostics`: the first-stage F should be above 10, and above 20 for a result you will quote. A weak instrument biases the estimate toward OLS and makes the interval too narrow.
- The estimate is the effect for compliers, the units whose d changed because of z. It need not hold for always-takers or never-takers.
- Compare with OLS. A gap between them is the size of the selection the instrument removed. Equal answers mean the instrument added only noise.
- The interval is wider than OLS by a large factor. Plan for a sample several times larger than OLS would need.
- With two or more instruments, run the over-identification test (`r.sargan.stat` and `r.sargan.pval`, or `r.wooldridge_overid`). A reject means at least one instrument breaks exclusion.
- Check the reduced form (y on z directly). It is the intent-to-treat effect, and it is valid when z is random.

Worked case (computed example, simulated):
- 3,000 users, z a random email nudge, d feature use, an unseen motivation raised both use and spend, true effect of use 2.0.
- OLS says 5.00.
- IV gives 2.25, SE 0.49, interval 1.28 to 3.22, first-stage F 171.5.
- OLS was more than double the truth because keen users chose the feature.

The same shape answers: did a client's paid boost raise sales when the boost budget was assigned by lottery, did seeing a suggested match raise replies when suggestions were shown at random, did a coaching call raise a consulting client's output when slots were drawn by lot.

Report: the instrument and the argument for exclusion, the first-stage F, the IV estimate with its interval beside OLS, and who the complier group is.
