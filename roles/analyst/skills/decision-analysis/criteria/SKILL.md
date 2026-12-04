---
name: decision-analysis-criteria
description: Choosing among options that score on several goals. Pareto filtering, weighted scores with min-max scaling, sweeping the weights, the epsilon-constraint approach, and Dirichlet weight sampling.
---

Use this when Drake asks: which option is best when cost, reach and effort all matter, which options can I drop outright, how much do my weights drive the answer, what is the best option that stays under a budget?

- Lay out a table: options in rows, goals in columns, each in its own unit, with a mark for which direction is better. Keep the units; they get scaled only inside the code.
- Pareto filter first. An option is dominated if another is at least as good on every goal and better on one. In numpy: `np.all(s*X[j] >= s*X[i]) and np.any(s*X[j] > s*X[i])`, where `s` is +1 for higher-is-better columns and -1 for lower-is-better. Drop dominated options and say which beat them; no weights are needed for that step.
- Scale each column to 0 to 1: `Z = (X - X.min(0)) / (X.max(0) - X.min(0))`, then `Z = 1 - Z` on lower-is-better columns. Score `Z @ w` with weights that add to 1.
- Min-max scores depend on the set of options, since the best and worst anchor the scale. Adding or removing one option can move the others' scores. Fix the scale on the full list, or on ranges Drake names, before comparing.
- Weights come from Drake, never from you. To get them, ask for swings: "going from the worst to the best cost versus the worst to the best reach, which matters more, and by how much?" Weight in proportion to the answer.
- Sweep the weight on the goal Drake is least sure of from 0 to 1, split the rest in their stated ratio, and list the winner at each step. Locate each change with `scipy.optimize.brentq` on the score difference of the two options.
- Sample all weights at random with `rng.dirichlet([1]*k, 20000)` and count each option's win share via `(Z @ W.T).argmax(0)`. An option that wins under 5% of draws is out; one that wins over 70% holds whatever the weights.
- Epsilon-constraint is the alternative with no weights: set a floor or cap on all goals but one (cost at most $2,000) and maximize the remaining goal among the options that pass. Use it when Drake has a hard budget or deadline.
- Weighted sums reward balanced options and hide a failure on one goal. Add a floor on each goal (reach of at least 50) before scoring.
- Goals measured with uncertainty (leads from a forecast) go through the simulation sub-skills first. Score the expected value, then check that the winner holds at the 10th percentile.
- Two goals only: skip the weights, plot one against the other, and let Drake pick a point on the Pareto frontier.
- Never present the weighted score as a measurement. It is Drake's priorities written in numbers; show the table beside it.

Computed example (no course file covers this): four ways to get leads for a client, with monthly cost, leads and hours: Organic (500, 40, 30), Paid (3,000, 150, 10), Mixed (1,800, 110, 20), Influencer (2,500, 90, 25). Influencer loses to Mixed on all three goals, so it drops out. With weights cost 0.3, leads 0.5, hours 0.2, scores are Organic 0.300, Paid 0.700, Mixed 0.562, Influencer 0.337. Sweeping the leads weight with the rest split 60/40 between cost and hours: Organic wins below 0.150, Mixed from 0.150 to 0.195, Paid above 0.195. Over 20,000 random weight sets Paid won 72.1%, Organic 22.6%, Mixed 5.3%, Influencer 0. With cost capped at $2,000, the most leads come from Mixed (110). The scale matters: with weights 0.4, 0.4, 0.2 Mixed scores 0.547 among four options and 0.400 against Paid alone.

Business uses: picking a posting platform for a client on cost, reach and setup hours, ranking matches on several data points, scoring consulting leads on fee, fit and effort.

Report: the table with directions, the dominated options and who beat them, the weights and who set them, the winner with its score, the weight values where the winner changes, the random-weight win shares, and the result under any hard cap.
