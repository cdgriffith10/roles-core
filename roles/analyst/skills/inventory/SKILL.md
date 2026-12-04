---
name: inventory
description: How much to hold, order or make ahead when demand is uncertain: EOQ, newsvendor, reorder points, safety stock, lot sizing, bullwhip.
---

These stock ideas hold for anything committed before demand is known: goods, prepaid capacity, staff hours booked ahead, drafts queued for posting, ad budget, API quota. Having too much costs something per unit left over, and too little costs something per unit short.

- Write down the two costs before any formula: what one unit left over costs (overage) and what one unit short costs (underage, including lost margin and goodwill). Ask Drake for any the data can't give. The answer moves more with these two than with the demand model.
- One commitment, one period (newsvendor): commit to the demand quantile at underage / (underage + overage). Read the quantile from the forecast's distribution, never from its mean.
- Repeating orders with steady demand: the economic order quantity trades the fixed cost per order against holding cost. Total cost is flat near the optimum, so round to a pack size or a calendar and say what the rounding costs.
- Repeating orders with uncertain demand: a reorder point covers demand over the lead time plus safety stock. Safety stock grows with the service level, with demand spread and with the square root of lead time; lead-time spread adds to it. With periodic review, cover the review period plus the lead time.
- Say which service level you mean. The chance of no stockout in a cycle and the share of demand filled from stock (fill rate) give different stock for the same number.
- Demand known and changing by period: dynamic lot sizing. In the uncapacitated case an optimal plan orders only when stock hits zero (Wagner-Whitin); with capacity limits, write the integer program and read the linear-programming skill.
- Parts that depend on a parent's schedule get their demand from that schedule and its lead times (requirements explosion), never from their own forecast.
- Fit demand on what was asked for, where the log shows it. Sales capped by a stockout understate demand.
- Pooling stock across locations or products cuts safety stock roughly with the square root of the count, less when their demands move together.
- Order swings wider than demand swings mean bullwhip: each stage forecasts from the orders below it, batches, and pads. Compare order variance with demand variance at each stage; share end demand, shorten lead times and shrink batches.
- Score a policy by simulating it on held-out demand history against the current rule: stock held, shortages, orders placed and total cost.

Report: the policy in one line (how much, when), its cost against the current rule, the service level reached under both definitions, and how far each cost input can move before the policy changes.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/inventory/<name>/SKILL.md when its line fits the work, and not before.
- newsvendor: one commitment before demand is known: critical ratio, the quantile to order, starting stock, expected profit at a quantity.
- eoq: repeating orders at steady demand: order quantity, quantity discounts, own production rate, the cost of rounding.
- safety-stock: buffer against uncertain demand and lead time: reorder point, order-up-to, service level against fill rate, pooling.
- lot-sizing: demand known by period: Wagner-Whitin as a shortest path, Silver-Meal, parts demand from a parent's schedule.
- bullwhip: orders swing wider than demand: variance ratio by stage, the forecast-driven amplification curve, causes and remedies.
