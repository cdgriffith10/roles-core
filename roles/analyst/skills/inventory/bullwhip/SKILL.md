---
name: inventory-bullwhip
description: Orders that swing wider than demand. Variance ratio by stage, forecast-driven order-up-to amplification, rationing and batching causes, and the remedies.
---

Use this when Drake asks: why do orders swing more than sales? Is the supplier or our own rule the cause? Would sharing data or smaller batches help?

- Measure first. Bullwhip ratio at a stage = Var(orders placed) / Var(demand seen). A ratio above 1 means amplification. Compute it per stage with `np.var(orders, ddof=1) / np.var(demand, ddof=1)` on the same weeks.
- Use period totals on the same calendar. Mixed weekly and monthly series, or orders shifted by the lead time, move the ratio.
- Four causes, each with its own test. Forecast updating: the ratio rises with lead time L and falls with the moving-average window p. Batching: orders come in lumps, many zero weeks. Rationing: orders jump when supply is short. Price promotions: orders spike before a price rise.
- For an order-up-to rule with S = (L + 1)·(moving average of window p) and iid demand, orders are q_t = d_t + (L + 1)(m_t − m_{t−1}). The ratio is (1 + a)² + a² with a = (L + 1)/p. It rises with L and falls as p grows.
- Check a measured ratio against that curve. A ratio far above it points to batching, rationing or promotions.
- Fixes by cause: share end-customer demand with every stage, lengthen the averaging window, cut lead time, shrink batches, drop the rationing rule, level prices. Vendor-managed inventory moves the order decision to the supplier, who sees stock and sales.
- Amplification compounds. Multiply the stage ratios to estimate what the top of the chain sees.
- Confirm a fix by simulating the same demand under the new rule (`numpy`, or `simpy` for queues and delays) and comparing the ratio, stock held and stockouts.
- A ratio near 1 with big swings in stock points to swings in end demand; fix the forecast there.
- Few weeks give a noisy ratio. Resample the weeks and quote the spread of the ratio.

Worked case (ISYE 3103, Bullwhip and VMI - Summer 2025.pptx, rationing slide; inputs as printed):
- two retailers each need 150, the supplier holds 200 and splits stock in proportion to orders. Each ordering 150 gets 100. Each ordering 250 also gets 100, and the supplier then sees 500 ordered against 300 real. Computed from the printed rule.
Computed example:
- iid demand mean 100, sd 10, moving-average window p = 5, lead time L = 2: simulated ratio 2.92, formula (1 + 0.6)² + 0.6² = 2.92. Window p = 20: 1.34 against 1.345 from the formula. L = 4, p = 5: 5.0.

The same shape answers: why a client's weekly ad spend requests swing more than their leads, why a freelancer pool's bookings swing more than client demand, why signups drive lumpy support staffing.

Report: the ratio at each stage with the series used, which cause fits the data, the simulated ratio under each fix, and the stock and stockout change that comes with it.
