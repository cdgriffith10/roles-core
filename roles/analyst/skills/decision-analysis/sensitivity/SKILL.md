---
name: decision-analysis-sensitivity
description: Finding which inputs flip a choice. One-way swings (tornado), break-even values with scipy, two-way grids, and the probability at which Drake is indifferent.
---

Use this when Drake asks: how wrong can my estimate be before the answer changes, which number should I check first, at what probability or price does the choice flip, is this recommendation fragile?

- Write the choice as a function `gap(inputs)` that returns option A's value minus option B's. Positive favors A. Every sensitivity step below calls this one function.
- One-way swing: move each input alone across the range Drake gave (use plus and minus 20% only when Drake gave no range), record `gap` at both ends, and sort by the size of the swing. That sorted list is the tornado chart; plot it as horizontal bars if Drake wants a picture.
- Break-even: `scipy.optimize.brentq(lambda x: gap(x), lo, hi)` returns the input value where `gap = 0`. It needs `gap` to change sign between `lo` and `hi`; if it does not, the choice never flips in that range, and that is a finding too.
- Report each break-even as a distance from the base value in percent. A flip inside Drake's own range is the fragile one. A flip at 3 times the base value can be ignored.
- Swing size and flip are different questions. The input with the widest swing may never reach zero; the one with a narrow swing may sit right on it. Rank by distance to the break-even.
- Probabilities need their own sweep. Run the whole decision at each prior from 0.05 to 0.95 and list the best option per prior; the changes mark the indifference probabilities. If Drake's range for the probability sits between two indifference points, the plan holds. If the range spans one, measure that probability first.
- Two inputs that interact (price and volume, cost and probability) get a grid: `np.meshgrid`, then the best option at each cell. Show the region where each option wins.
- Move inputs only within what could happen. A swing across an impossible range gives a long bar and no information.
- Name the inputs you held fixed. The tornado covers what you swung.
- A choice that survives every swing in Drake's ranges is settled; say so and stop. One that flips inside a range gets a recommendation to measure that input before committing.

Worked case (ISYE 3232 Dai textbook, Examples 1.5 and 1.6, as printed): understock cost 10, overstock cost 2, unit cost 4, fixed order cost 30, demand Uniform(10, 20), 10 items on hand; not ordering costs $50 against $65 for ordering. The text derives the critical inventory 7.5: with fewer items on hand, order. Computed with `brentq` on the same setup: the other break-evens are fixed order cost 15 (down 50%), understock cost 13.71 (up 37%) and unit cost 1.51 (down 62%). Swing for plus and minus 20% on the cost gap (order minus no-order, base 15): understock cost 22.0 to 7.1, fixed cost 9.0 to 21.0, unit cost 10.7 to 18.7, overstock cost 14.5 to 15.5. Fixed cost sits nearest its flip.

Computed example, prior sweep on the trees sub-skill's campaign (cost 30, returns 100 or 10, pilot costs 2): launch alone breaks even at prior 0.222. The pilot is best from prior 0.115 to 0.448, and launching without it is best above 0.448. At prior 0.4 the pilot leads by 1.4, so an estimate of 0.5 instead flips the plan.

Business uses: how low a client's conversion rate can fall before a campaign loses money, the price of a platform tier where growth turns negative, hours per project at which a fixed-fee quote stops paying.

Report: the gap function and its units, the sorted swing table, each break-even with its percent distance from base, the probability sweep, the inputs held fixed, and the one input to measure first.
