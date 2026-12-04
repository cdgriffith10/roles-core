---
name: causal-inference-matching
description: Propensity scores, matching and weighting. Treated and untreated units differ in measured traits, and you want the effect with those traits balanced.
---

Use this when you ask: do clients who run video earn more, once I account for size and past results? Does the group that took the offer differ from the group that did not, and can I make them comparable?

- The method removes only measured confounders. A hidden driver of both the change and the outcome survives it; finish with a sensitivity bound from the parent skill.
- Fit the propensity score, the chance of treatment given traits: `LogisticRegression().fit(X, t).predict_proba(X)[:, 1]` from scikit-learn. Include every common cause of treatment and outcome; leave out anything the change causes.
- Check overlap first: compare the score ranges of the two groups. Drop or flag units outside the shared range; no method can compare a unit with nobody like it.
- Weighting: weights 1/p for treated and 1/(1−p) for control give the average effect for all units. Trim scores below 0.05 or above 0.95 when weights explode.
- Matching: 1:1 nearest neighbor on the logit of the score (`NearestNeighbors(n_neighbors=1)`), with a caliper of 0.2 SD of the logit. Count how many treated units found a match; report the loss.
- Matching gives the effect on the treated; weighting gives the effect on everyone. Name which one you computed.
- Balance decides success, not the score model's fit. Compute the standardized mean difference of each trait after weighting or matching: |SMD| under 0.1 is balanced. Report before and after.
- Do not take the standard error from the pair differences. Bootstrap the whole pipeline (score model, matching, effect) instead.
- Adding the traits to a plain regression gives the same answer when the model is right and overlap is good. Run both as a cross-check.

Worked case (computed example, simulated):
- 4,000 accounts, treatment more likely with more followers and past engagement, true effect 3.
- The naive difference is 5.06.
- Standardized differences before: 0.78 and 0.46.
- Inverse-probability weighting gives 2.97, with differences after of 0.01 and 0.00.
- Matching with the caliper kept 1,614 of 1,617 treated units and gives 2.94.

The same shape answers: do clients who adopted a posting tool grow faster than similar clients who did not, do matched pairs who met through the platform stay longer than similar pairs who did not, do consulting clients with a kickoff workshop renew more than similar clients without one.

Report: the traits in the score, the overlap and any units dropped, the balance table before and after, the effect and which group it covers, and the bootstrap interval.
