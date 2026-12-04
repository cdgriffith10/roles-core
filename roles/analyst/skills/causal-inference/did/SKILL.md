---
name: causal-inference-did
description: Difference-in-differences and event studies. A change reached some units at a known date and other units never got it.
---

Use this when you ask: did the new posting schedule lift reach for the clients who got it, compared with those who did not? Did the price change move signups, with a group that kept the old price as the yardstick?

- The estimate is (treated after − treated before) − (control after − control before). It removes anything that moved both groups alike, and anything fixed about each unit.
- The one assumption is parallel trends: without the change, the treated group would have moved as the control group did. You cannot test it after the change. You can test it before.
- Two-group, two-period form: `smf.ols("y ~ treat*post", d).fit(cov_type="cluster", cov_kwds={"groups": d.unit})`. The `treat:post` coefficient is the effect.
- Cluster the standard errors by unit. Repeated weeks of one account are not independent, and plain OLS errors come out far too small.
- Event study: one dummy per period for the treated group (`treat × week`), the period before the change left out as the reference, and unit and period fixed effects (`C(unit) + C(week)`). Leave `treat` itself out, since the unit effects absorb it.
- Read the lead coefficients, the periods before the change. They should sit near 0 with intervals that cover 0. A drift up before the date means the groups were already diverging.
- Need at least about 20 units per side for clustered errors to hold. With 3 or 4 treated units, use the synthetic sub-skill.
- Traps: the control group got a spillover (clients share an audience), units chose the change because of where they were heading, and the change date differs by unit. Staggered start dates break the plain two-way model; estimate each start cohort against never-treated units.
- Check the outcome scale. A percent change needs the log of y; a $ change needs y.

Worked case (computed example, simulated):
- 40 accounts, 20 got a new schedule in week 7, weekly reach for weeks 1 to 12, true lift 8.
- Group means: treated 105.37 before, 119.59 after; control 105.39 before, 111.22 after.
- The difference of differences is 8.39, clustered SE 0.62, interval 7.18 to 9.61.
- The event study leads (weeks 1 to 5 against week 6) are 0.47, 0.16, −0.39, 0.08, −1.59, each with SE 1.5 to 1.9, so no pre-trend.
- The post coefficients run 6.84 to 10.39.

The same shape answers: did a client's new content mix change engagement against clients who kept the old mix, did a new matching rule change reply rates for the cities that got it first, did a retainer price change shift renewals.

Report: the groups and dates, the estimate with its clustered interval, the lead coefficients, and what could have hit only the treated group at that date.
