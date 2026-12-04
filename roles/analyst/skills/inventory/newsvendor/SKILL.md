---
name: inventory-newsvendor
description: One commitment before demand is known. Critical ratio, the quantile to order, starting stock on hand, and expected profit at a chosen quantity.
---

Use this when Drake asks: how many should we buy or book for one event, one launch or one period? Is the extra unit worth its risk? We already hold some, how many more?

- Applies when you commit once, demand arrives after, and leftovers lose value or carry over for little. Repeating orders with steady demand belong to the EOQ sub-skill.
- Underage cu = price − cost (margin lost per unit short, plus any goodwill cost). Overage co = cost − salvage. Ask Drake for both before computing.
- Critical ratio r = cu / (cu + co). Order the demand quantile at r: `scipy.stats.norm.ppf(r, mu, sd)` for a normal forecast, `np.quantile(history, r)` for a sample. Round up to a whole unit or pack.
- r above 0.5 means order above the mean; below 0.5, order below it. The mean is the answer when cu = co.
- Starting stock w: order `max(0, S* − w)`, where S* is the quantile above. If w is at or past S*, order nothing.
- Expected sales at Q for a normal demand: `mu − sd*(norm.pdf(z) − z*(1 − norm.cdf(z)))`, z = (Q − mu)/sd. Profit is price × sales + salvage × (Q − sales) − cost × Q.
- Fit the demand on what customers asked for. Sales capped by a stockout understate demand, so the quantile comes out too low.
- A normal forecast needs a sd small next to the mean. With mu = 20 and sd = 15 the left tail goes negative; use a gamma, a Poisson or the sample.
- The answer moves with r, so test cu and co at ±25% and report the order range. A flat profit near Q* means rounding costs little.
- Many products under one budget or one shelf: the quantile per product breaks the limit; add the constraint and solve a small program (see the linear-programming skill).
- Leftover stock carries into the next period as w. Re-solve each period with the same S*, ordering up to it.

Worked case (ISYE 3103, Newsvendor Summer.pdf, lemonade stand; inputs as printed: mean 100, sd 30, cost $0.25, price $0.75, leftovers $0.10):
- cu = 0.50, co = 0.15, r = 0.769, z = 0.736, Q* = 122.1 pints. Expected profit is $44.07 at 122 and $42.22 at the mean, 100. The answer is computed; the course file prints no value.
Worked case (same file, roses with starting inventory; inputs as printed: cost $2, price $4, leftovers donated, mean 70, variance 25, 30 roses on hand):
- cu = co = 2, r = 0.5, S* = 70, order 70 − 30 = 40 roses. Computed.

The same shape answers: how many drafts to queue for a campaign that expires, how many prepaid ad impressions to buy before a launch, how many consulting hours to staff for a bid that may not land.

Report: cu and co with their source, the ratio, the quantity with the demand model behind it, expected profit against the current rule, and the order range when cu and co move ±25%.
