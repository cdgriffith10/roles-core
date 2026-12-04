---
name: process-flow-batching
description: Choosing a batch or lot size. Economic order quantity, process batches with setups against wait to fill, transfer batches, and the capacity floor on batch size.
---

Use this when Drake asks: how many to do at once? Is a bigger batch saving setup or making clients wait? What is the smallest batch that keeps up with demand? How often should we reorder or republish?

- Name the two sides. Process batch: items worked together on one setup, which saves setup time and raises the wait for every item. Transfer batch: items moved together between stages, which saves handling and delays the next stage. Lot size for stock: how much to order or make per run.
- Economic order quantity: cost per unit time = K × D / Q + h × Q / 2, with K the cost per setup or order, D demand per unit time and h holding cost per unit per unit time. Q* = sqrt(2 × K × D / h), cost = sqrt(2 × K × D × h), interval T* = Q* / D. Check numerically with `scipy.optimize.minimize_scalar`.
- The cost curve is flat near Q*. A round number within 10% of Q* costs under 1% extra, so pick the Q that fits the calendar.
- EOQ assumes constant demand, instant production and no shortages. With a finite production rate p above demand, use Q = sqrt(2 × K × D / (h × (1 − D / p))).
- Capacity floor with setups: items arrive at rate lambda, each takes t, each batch of k takes a setup s. Utilization u = lambda × (t + s / k). It must stay below 1, so k exceeds lambda × s / (1 − lambda × t). Below that k the queue grows without limit.
- Wait to fill: an item waits (k − 1) / (2 × lambda) on average for its batch to form. Add the queue wait for the batch, then the batch process time s + k × t.
- Queue wait for batches: Kingman with batch arrivals at lambda / k, arrival CV² of 1 / k (for Poisson items) and service CV² of 0. Check it against `simpy` before you rely on it.
- Total cycle time against k is a U shape: small k overloads the server, large k makes items wait to form. Tabulate it and take the low point, then check that u is below 0.85.
- Transfer batch of k items through a line: CT rises by about k times the cycle through the batch, and TH falls if WIP is capped at the same item count (see the printed case).
- Trap: reordering costs hide in staff hours. Put a dollar figure on K before you trust Q*.

Worked case (ISYE 4112, ch5 slides, EOQ example; as printed): demand 20 per week, changeover $10, holding $0.1 per unit per week. Q* = 63.25, cost $6.32 per week, T* = 3.16 weeks. Q = 64 costs 6.33, Q = 63 costs 6.32, 60 (every 3 weeks) costs 6.33, 70 (3.5 weeks) costs 6.36. Rerun with scipy: Q* = 63.246.

Course case 2 (ISYE 4112, ch2 slides, unbalanced CONWIP line with batching; as printed): station times 1, 2 and 1 minutes, batch size k = 2, two jobs in the line. CT = k × T0 = 8 minutes, so TH = 2 / 8 = 1/4 job per minute and u = 1/2.

Computed example (simpy check): items at 0.2 per minute, 2 minutes each, 10 minute setup per batch. The floor is k above 3.33. Total cycle time in minutes by k from simulation: 4 gives 44.4 (u = 0.9), 5 gives 35.7, 6 gives 37.4, 8 gives 44.4, 20 gives 97.6. The approximation gives 45.8, 38.0, 39.5, 46.5 and 98.8, so use k = 5 and expect the approximation to run 3 to 7% high.

The same trade sets how many posts to produce per shoot or per scheduling session, how often to send a client report, how many matches to review per batch, and how often a consulting retainer invoices.

Report: K, h, D or lambda, t and s with their source, Q* or the capacity floor, the cycle-time table across batch sizes, the chosen size, and the simulation check.
