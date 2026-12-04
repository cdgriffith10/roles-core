---
name: inventory-eoq
description: Repeating orders at steady demand. Economic order quantity, quantity discounts, finite production rate (EPQ), and what rounding to a pack size costs.
---

Use this when Drake asks: how often and how much should we reorder? Is the bulk discount worth taking? What does ordering by the calendar cost us?

- Applies when demand per year D is close to steady, each order has a fixed cost K, and holding costs h per unit per year. Uncertain demand adds safety stock; read the safety-stock sub-skill.
- Q* = sqrt(2KD/h). Annual cost K·D/Q + h·Q/2 equals sqrt(2KDh) at Q*. Keep D, K and h in the same time unit.
- Set h from the full cost of holding: capital, storage, spoilage and obsolescence, often 15 to 30% of unit price per year. Ask Drake which parts apply.
- The cost curve is flat near Q*. Compute the cost at the pack size or calendar you would use and report the gap; a 10% miss in Q costs under 1%.
- All-units discount: for each price tier compute Q* with that tier's price (h = i × price). If Q* falls below the tier's minimum, use the minimum. Total cost = price·D + K·D/Q + h·Q/2. Compare tiers by total cost, never by unit price.
- Finite production rate P (you make it yourself): Q* = sqrt(2KD / (h(1 − D/P))). It is larger than the EOQ because stock builds at the net rate P − D.
- Check the minimum by code: `scipy.optimize.minimize_scalar(cost, bounds=(1, big), method="bounded")` must agree with the formula.
- Treat K as a cost that goes away if you order less often, such as setup time or shipping. A K that does not change with order count does not belong.
- A changing D, or a D that depends on price, breaks the formula. Use the lot-sizing sub-skill for demand by period.
- Hold-cost spikes (a perishable that ages) need a different model; say so and stop.
- Convert Q* to a calendar: time between orders = Q*/D. Order on a regular date near that gap and check the quantity that date implies.

Worked case (computed example):
- D = 12,000 units/yr, K = $100, h = $2/unit/yr. Q* = 1,095.4, cost $2,190.9. Ordering 1,000 costs $2,200, 0.42% more. With a price of $10 (h = 20% of price) the best total is $122,191 at Q = 1,095. A price of $9.50 for orders of 2,000 or more has Q* = 1,124 below the minimum, so Q = 2,000 and the total is $116,500: take the discount. At P = 40,000/yr production the quantity grows to 1,309.

The same shape answers: how large a prepaid ad block or software seat bundle to buy at a time, how often to run a fixed-cost client reporting batch, how often to reload a platform's credit balance.

Report: Q* and orders per year, total cost against the current rule, the cost at the practical rounding, the h and K used with their source, and the tier chosen with the break-even price.
