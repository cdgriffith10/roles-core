---
name: inventory-safety-stock
description: Stock held against uncertain demand and lead time. Reorder point (Q,R), order-up-to (s,S) and periodic review, service levels, fill rate, lead-time spread and pooling.
---

Use this when Drake asks: what reorder point keeps us out of stockouts? How much buffer for a 95% target? Does one shared pool beat one per site?

- Fixed lead time L, per-period demand mean mu and sd sigma: sd over lead time = sigma·sqrt(L). Safety stock = z·sigma·sqrt(L), reorder point R = mu·L + safety stock, with z = `norm.ppf(service)`.
- Lead time varies with sd sL: sd over lead time = sqrt(L·sigma² + mu²·sL²). Check this term first; it often dominates.
- Periodic review every T periods: protect over T + L, so replace L with T + L. The order-up-to level S = mu·(T + L) + z·sigma·sqrt(T + L).
- (Q, R) watches stock all the time and orders a fixed Q at R. (s, S) checks at set times and orders up to S when stock is at or below s. Use the first for cheap checks, the second when each order has a high fixed cost.
- Cycle service is the chance of no stockout in a cycle. Fill rate is the share of units filled from stock: 1 − sd_L·G(z)/Q, with loss function G(z) = pdf(z) − z·(1 − cdf(z)). Solve for z with `scipy.optimize.brentq`. Ask Drake which target the contract uses.
- Sigma is the spread of per-period demand when the order follows a fixed rule, and the spread of forecast error when a forecast drives the order. Use the error of the forecast the buyer used.
- Pooling n locations with independent demand cuts the total safety stock by sqrt(n). Correlated demand cuts it by less; compute it from the covariance.
- The sqrt(L) rule needs uncorrelated periods. Check the autocorrelation of demand first; positive autocorrelation makes the sd over lead time larger.
- Round R up, then simulate the policy on history for stockouts and average stock before you hand it over.
- A target of 99.9% sets z near 3.1 and needs the tail of demand, which a short history cannot give. Say so.
- Log each stockout with its cause. A stockout in a lead time longer than assumed points to L; raising z will not fix it.

Worked case (computed example):
- demand 40/day, sd 12/day, L = 5 days, 95% cycle service, Q = 400. z = 1.645; sd over lead time 26.83; safety stock 44.1; R = 244.1. With lead-time sd of 1 day the sd over lead time becomes 48.17, safety stock 79.2, R = 279.2. At z = 1.645 the fill rate is 99.86%; a 98% fill rate needs z = 0.221, safety stock 5.9. Four independent sites holding 44.1 each (176.5) need 88.3 when pooled.

The same shape answers: how many API calls or ad credits to keep in reserve, how many staff hours to hold open for client requests, how deep a post queue to keep for a slow approval cycle.

Report: the policy (R and Q, or s and S) with review period, the service target and which definition, the sd inputs with their source, the stock held against the current rule, and the simulated stockouts.
