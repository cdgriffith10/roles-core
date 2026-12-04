---
name: hypothesis-testing
description: Decide whether a difference or effect is real or noise, and how big it is.
---

- Write the claim to test in words, and the decision it changes, before you look at any result.
- Fix the test, the threshold and the sample size or stopping rule before you run it. Picked after seeing the data, the p-value means nothing. Checking as data arrives and stopping at the first significant result inflates false positives; if Drake must look early, use a sequential test.
- Match the test to the data: Welch's t-test for two means, a chi-square or two-proportion test for rates, a permutation test or bootstrap when the data is skewed, small or odd. When unsure, use the permutation test; it assumes the least and is easy to explain. When the same units saw every arm, test the per-unit differences: a paired t-test or a sign-flip permutation.
- Check **IID (Independent and Identically Distributed)** before picking a test or formula: test at the level where things vary (many rows from one source, repo, client or user count as one unit, not many — cluster or block-bootstrap when units repeat), and check for time drift or non-stationarity across the run. State explicitly whether IID held or how dependence was handled.
- Count every test you ran, including the ones you dropped. With many tests some pass by chance: use **Holm** to control family-wise error rate (FWER) on confirmatory verdicts, or **Benjamini-Hochberg (FDR)** on exploratory screens (`statsmodels.stats.multitest.multipletests`), and report the full test count.
- **Equivalence and non-inferiority (TOST):** a non-significant difference ($p > 0.05$) never proves two arms are equal. To prove an arm stays within a pre-registered margin $\pm m$ (or loses at most $m$), run Two One-Sided Tests (TOST): the $(1 - 2\alpha)$ confidence interval (e.g., 90% CI for $\alpha = 0.05$) must lie strictly inside $[-m, +m]$ (or above $-m$ for non-inferiority). This is the rule behind `microlab`'s `cut` and A/A soundness checks.
- Report the effect size and its interval first, the p-value second. A small p-value can sit on a tiny effect. A large p-value means the data could not tell, so say what size of effect the data could have detected.
- With observational data, a test says a difference is unlikely to be noise. It says nothing about cause.

## Why a study ends with no clear answer

Check these three before the run, and name the one that applied after it.

- Too few units for the effect. Work out the smallest effect the planned units and passes can detect. If that is larger than the effect worth acting on, add units, add passes, pool a second benchmark, or do not run.
- The true effect is smaller than hoped. A change to a prompt, skill or harness layer tends to move a benchmark by a few points. Size the study for the smallest effect worth acting on, never for the effect you hope to see.
- Run noise on agent benchmarks. The same agent on the same tasks scores differently each run. On SWE-bench Verified the standard deviation between repeated runs of one configuration ran from 0.7 to 1.8 points (arXiv 2602.07150, 10 runs each of 12 configurations, three open models, two scaffolds). To detect a 2-point gain at 80% power takes 2 runs per arm at a deviation of 0.7, 9 at 1.5 and 13 at 1.8. A smaller task set is noisier. Measure the noise first: repeat the unchanged arm and print its spread.

## What counts as a gain

- A gap of 0.7 to 1.8 points between two single runs is the size of the noise. Report it as no result. It carries no weight for production until repeated runs put the interval of the gain clear of zero.
- A gain whose interval clears zero is real. Whether to ship it is a second question: the gain times the value of a solved task, against the added cost in tokens, time and words to maintain. Print the break-even value when Drake has set no value.
- An unresolved result means the data could not tell. Say what size of effect it could have detected. Do not keep or cut on it.
