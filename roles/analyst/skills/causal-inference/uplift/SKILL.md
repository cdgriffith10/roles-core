---
name: causal-inference-uplift
description: Uplift modeling. Who changes behavior because of an offer, email or ad, estimated per person from a randomized test, and scored by the lift among the people the model picks.
---

Use this when Drake asks: who should get the offer? Which clients does an email move, and which would have bought anyway? Is the campaign wasted on people who were going to act?

- Uplift is the change an action causes in one person's chance of the outcome: P(outcome | treated, traits) − P(outcome | untreated, traits). A response model answers a different question, who is likely to buy, and it ranks people who buy with or without the offer at the top.
- The data must come from a test where the offer was assigned at random, with every trait recorded before assignment. Without random assignment, read the matching sub-skill first; an uplift model fitted to self-selected treatment learns who chose the offer.
- Four kinds of people: those the offer moves, those who act anyway, those who never act, and those the offer puts off. Targeting pays on the first group and loses on the last.
- Two-model method, the plain baseline: fit one classifier on treated rows and one on control rows (`HistGradientBoostingClassifier` from scikit-learn), then score uplift as the difference of the two predicted chances. Keep the models shallow; each one's noise adds in the difference.
- One-model check: fit a single model on the traits, the treatment flag and their interactions, and score each person with the flag on and off. Agreement between the two methods on who ranks high is a sign the ranking is real.
- Nobody's uplift is observed, so there is no per-person error to score. Evaluate on held-out test rows by group: sort by predicted uplift, cut into fifths, and in each fifth take the treated rate minus the control rate. A working model shows lift falling from the top fifth to the bottom.
- Give each fifth's lift its standard error, sqrt(p1(1−p1)/n1 + p0(1−p0)/n0). Uplift is a difference of two rates, so it needs several times the rows a response model needs. Fifths whose intervals overlap are not separated.
- The decision number: extra outcomes from treating the top share against treating everyone and against treating nobody, with cost per contact subtracted. State the share and the break-even lift.
- A negative lift in the bottom group is worth money only if its interval excludes zero. Otherwise say the bottom group shows no effect.
- Check the model before trusting it: the average predicted uplift should sit near the test's overall lift, and the ranking should hold on a second holdout or a later campaign.
- Packages built for this (causalml, econml) exist and are outside the analyst environment; this skill's script used scikit-learn alone.

Worked case (computed example, seed 7, 40,000 people, offer assigned to half at random, half the rows held out; true lift is +10 points for 40% of people, −4 points for 20%, and 3.2 points on average):
- Overall lift on the holdout: 3.1 points.
- Top 30% by the two-model uplift score: lift 8.7 points (true 9.0). Top 30% by the response model: 7.1 points (true 5.7). A random 30%: 1.9 points (true 3.2).
- Lift by fifth of predicted uplift: 9.4, 7.5, 1.2, −2.2, −0.7 points. Each fifth's standard error is about 1.3 points, so the bottom two fifths are not separated from zero.
- Per 10,000 people: treating everyone adds 307 buyers; treating the top 30% by uplift adds 261 with 30% of the contacts; the top 30% by response adds 213.

The same shape answers: which followers a boosted post converts, which lapsed clients a win-back message recovers, which members a match suggestion brings back to the platform.

Report: the test and how assignment was made, the method, lift by fifth with standard errors, the share to treat with extra outcomes and cost, and what a second holdout showed.
