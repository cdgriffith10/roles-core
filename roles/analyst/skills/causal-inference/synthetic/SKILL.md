---
name: causal-inference-synthetic
description: Synthetic control and interrupted time series. One unit, or a handful, changed on a known date, and a weighted blend of other units or its own past stands in for the counterfactual.
---

Use this when you ask: what would this client's reach have been without the new strategy? What did the campaign do to one region's sales when no other region got it?

- Synthetic control fits when one or a few units changed, you hold 20 or more periods before the change, and 5 to 30 untreated donor units exist.
- Choose non-negative weights that sum to 1 and match the treated unit's pre-change path: `scipy.optimize.minimize(..., method="SLSQP", bounds=[(0,1)]*J, constraints={"type":"eq","fun": lambda w: w.sum()-1})`. The gap after the change is the effect.
- Show the pre-change fit. Report the pre-change RMSE; if it is large next to the effect, the method has not earned a claim.
- Weights should be few and sensible. Look at which donors carry weight and check they resemble the treated unit. Drop donors hit by their own shocks in the window.
- Inference by placebo: rerun the method with each donor as the fake treated unit. Compute the ratio of post-change to pre-change RMSE for each. The treated unit's rank among the J + 1 ratios is the p-value (rank 1 of 13 is 0.08).
- Interrupted time series is the fallback with no donors: `smf.ols("y ~ t + post + since", d).fit(cov_type="HAC", cov_kwds={"maxlags": 2})`, where `post` is 0 or 1 and `since` counts periods after the change. `post` is the level shift, `since` the slope change.
- ITS assumes the old trend would have continued. A change in season, a rival's move or a platform update at the same date breaks it. Add a comparison series when one exists.
- Do not extrapolate a trend far past the change. The longer the horizon, the less the counterfactual holds.

Worked case (computed example, simulated):
- one treated unit and 12 donors, 40 periods, change at period 31, true effect 6.
- Three donors carry weight 0.41, 0.11 and 0.47; pre-change RMSE is 0.50.
- The mean post-change gap is 6.01.
- The treated unit's post/pre RMSE ratio is 12.2 against a donor maximum of 1.6, rank 1 of 13.

The same shape answers: what did one client's rebrand do to follower growth against similar accounts, what did a new city launch do to match rates against cities that did not launch, what did a price change do for one consulting service line.

Report: the change date, the pre-change fit, the donor weights, the gap path with the placebo ranking, and events at the same date other than the change.
