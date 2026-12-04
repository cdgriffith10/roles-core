---
name: information-measures
description: Measure how diverse a set of items is, and how much information a distribution or a variable carries. Vendi Score, entropy, KL divergence, mutual information.
---

- Name the items, the question and the decision before you pick a measure.
- For diversity of a set, use the Vendi Score: exp of the Shannon entropy of the eigenvalues of K/n, where K is the n×n matrix of pairwise similarities. It reads as the effective number of distinct items: 1 when all items are identical, n when no two are alike.
- The score depends on the similarity function. Report the function, and say why it fits the items.
- The score can't exceed n, so a larger set can score higher. Compare sets of equal size, or subsample to a common size.
- Diversity says nothing about quality. Pair it with a quality measure and show both (Self-MoA regresses performance on both).
- Example, MeshD: to test a candidate agent, swap it in for one team member so n stays fixed. Average the Vendi Score of the team's answers over the prompts, with and without the swap, and divide the change by the SD of that average across the mixtures the gate was fit on. That is Δd_z in the gate α·Δq_z + β·Δd_z > 0 (vault note "The formula for when to use multiple models and mix compared to the strongest model"). Near 0, the new agent repeats what the team already says.
- Entropy: the spread of one distribution, in bits or nats. Zero when one outcome is certain; highest when all outcomes are equally likely.
- KL divergence: the cost of using distribution Q when P is true. It is not symmetric and is infinite where Q gives zero chance to something P allows.
- Mutual information: how much knowing one variable cuts the uncertainty about another. Zero means independent, and it catches curves a correlation misses.
- Estimates from small samples run biased. Say n, and the binning or estimator you used.
- Report each number with its unit, beside its do-nothing baseline: identical items for the Vendi Score, shuffled labels for mutual information.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/information-measures/<name>/SKILL.md when its line fits the work, and not before.
- entropy: how spread out or concentrated counts are across categories: scipy entropy, effective number of categories, Simpson, HHI, small-sample correction.
- divergence: has a mix drifted, or how wrong is a forecast distribution: KL, cross-entropy, Jensen-Shannon, PSI, chi-square, resampled baseline.
- dependence: which columns carry information about an outcome: mutual_info_regression, mutual_info_classif, mutual_info_score, shuffled-outcome baseline.
- vendi: effective number of distinct items in a set: Vendi Score code, kernel choice and gamma, subsampling for equal size, order q.
