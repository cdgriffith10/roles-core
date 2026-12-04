---
name: decision-analysis-trees
description: Decision trees in code. Decision and chance nodes, rollback from the last stage, Bayes flips for test results, and options to stop or wait.
---

Use this when Drake asks: should I launch now or test first, what is the best plan across two or three stages, what do I do after each possible test result, what is the expected profit and the worst case of each path?

- Nodes: a decision node (square) takes the maximum of its branches' values, a chance node (circle) takes the probability-weighted average, a leaf holds the payoff. Put costs paid along a path into the leaf, so every leaf is a final net payoff.
- Code it as nested tuples and one recursive function: leaf returns its value, chance returns `sum(p * roll(child))`, decision returns `max(roll(child))`. Keep the best branch's label with the value, so the plan can be read off.
- Check each chance node's probabilities add to 1 before rolling back (`assert abs(sum(p) - 1) < 1e-9`).
- Tests and pilots come with accuracy: `P(good | success)` and `P(good | fail)`. The tree needs the reverse. Flip with Bayes: `P(good) = prior*ph_s + (1-prior)*ph_f`, then `P(success | good) = prior*ph_s / P(good)`. Show both posteriors; a "bad" result that leaves a 15% success chance may still say go.
- The order of nodes follows what Drake knows when. A decision placed after a test result can use that result; one placed before cannot. Misplaced nodes make information look free.
- Always include "do nothing" and "wait" as branches, and the option to stop after the test. Without the stop branch, a test can only look worse than it is.
- Show each plan's expected value with its worst leaf and the probability of that leaf. Two plans close in expected value can differ by a lot in the loss.
- The test's price has a ceiling: the plan with the test beats the best plan without it only while its cost stays under (expected value with the test, before its cost) minus (best expected value without it). Report that ceiling.
- Payoffs that arrive over months need discounting to one date (`value / (1 + r)**t`) before they enter a leaf. Name the rate.
- More than about 30 leaves means the tree has outgrown paper. Replace the continuous uncertainties with the simulation sub-skills and keep the tree for the main choices.

Worked case 1 (ISYE 3232 Dai textbook, Example 1.5, as printed): understock cost 10, overstock cost 2, unit cost 4, fixed order cost 30, demand Uniform(10, 20), 10 items on hand. Not ordering costs $50 expected; ordering 5 more costs $65. The text's answer: do not order. Computed check by `scipy.integrate.quad`: 50.0 and 65.0.

Computed example, test then launch: a campaign costs 30 and returns 100 on success, 10 on failure; prior success 0.4. Launch now: expected net 16.0, worst leaf -20. A pilot costing 2 flags good with probability 0.8 given success and 0.25 given failure. P(good) = 0.47; P(success given good) = 0.681, given bad 0.151. After good, launch is worth 41.3; after bad it is worth -6.4, so stop. Pilot plan: 0.47 x 41.3 - 2 = 17.4, 1.4 above launching now. The pilot pays while its cost stays under 3.4. The recursive rollback returned 17.4.

Business uses: whether to run a paid pilot post before a client's full campaign, a trial week before a platform feature goes live, quote now or scope first for a consulting lead.

Report: the tree (nodes in order of what is known), every probability with its source, the plan with its expected value and worst leaf, the best action after each test result, and the test-cost ceiling.
