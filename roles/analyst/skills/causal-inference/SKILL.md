---
name: causal-inference
description: Whether one thing caused another when nobody assigned it at random, and how big the effect is.
---

- State the counterfactual: what the outcome would have been without the change, for the same units over the same window. Name the units, the change, the outcome and the window.
- Sketch the causal graph: the change, the outcome, what drives both, and what the change works through. Adjust for the common causes. Leave out what lies on the path, and what both the change and the outcome cause.
- Pick the design from how the change was assigned. A cutoff on a score: regression discontinuity. A change that reached some units at a known time: difference-in-differences or an event study. An outside force that moves the change and touches the outcome only through it: instrumental variables. Only measured confounders: matching or weighting, after checking that the groups overlap.
- For one unit with a long history and no clean comparison, build a synthetic control or an interrupted time series, and show the fit before the change.
- Test the design's assumption on the data: parallel trends before the change, no bunching at the cutoff, balance after matching.
- Run placebo tests: a fake date, a fake cutoff, or an outcome the change can't touch. An effect there means the design picks up something else.
- Look for reverse causation and selection. Ask whether the outcome drove the change, and whether units took the change because of where they were already headed.
- Say how strong a hidden confounder would need to be to erase the result (an E-value or a sensitivity bound).
- Report the effect with its interval, the units it applies to, and the assumption it rests on. When no design fits, say the data shows association only, and name the experiment that would settle it.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/causal-inference/<name>/SKILL.md when its line fits the work, and not before.
- did: a change reached some units at a known date and others never got it: difference-in-differences, event study, lead checks, clustered errors.
- discontinuity: a score and a cutoff decide who gets the change: local linear fit at the cutoff, window widths, bunching check, placebo cutoffs.
- instruments: an outside push, such as a random nudge, moves who takes the change: two-stage least squares, first-stage F, complier effect, over-identification test.
- matching: treated and untreated units differ in measured traits: propensity scores, matching, weighting, overlap and balance checks.
- synthetic: one or a few units changed on a known date: synthetic control with placebo ranking, interrupted time series.
- uplift: who an offer, email or ad moves, from a randomized test: two-model and one-model uplift, lift by fifth, share to treat.
