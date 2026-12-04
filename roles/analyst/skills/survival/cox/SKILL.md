---
name: survival-cox
description: Which drivers speed or slow the event. Cox proportional hazards regression, hazard ratios, the proportional-hazards check, stratifying, and drivers that change over time.
---

Use this when Drake asks: which traits of a client or user predict leaving, by how much, and does the effect hold after adjusting for the others?

- Fit with `CoxPHFitter().fit(df, 'duration', 'event')`. The data frame holds the two time columns and numeric drivers; make dummies for labels first (`pd.get_dummies(..., drop_first=True)`).
- Read `exp(coef)`, the hazard ratio (HR), with its interval from `m.summary`. HR 0.53 means at any moment the group has 53% of the baseline's hazard rate, which is 47% lower. HR compares rates per unit of time; it says nothing directly about durations or probabilities.
- A numeric driver's HR is per one unit. Scale it to a unit Drake uses (per 10 posts, per 1000 followers) before fitting, or z-score it and say so.
- Rule of thumb: at least 10 events per driver, counting events and not rows. A table of 5000 rows with 40 events supports 4 drivers.
- Check proportional hazards with `lifelines.statistics.proportional_hazard_test(m, df, time_transform='rank')`. A small p, plus a Schoenfeld plot that slopes, means the HR drifts with time. Fixes: `strata=['plan']` in `.fit` (no HR for the stratum variable, but each stratum keeps its own baseline), or split the time axis and fit each part.
- Many drivers or overlap among them: `CoxPHFitter(penalizer=0.1)` shrinks the coefficients. Choose the penalty by cross-validation (`lifelines.utils.k_fold_cross_validation`).
- Concordance (`m.concordance_index_`) near 0.5 is chance, 0.7 is useful. A driver can have a clear HR and a concordance of 0.6; both go in the report.
- Predict with `m.predict_survival_function(new_rows, times=[12])` and give S(12) per profile, which a client understands better than an HR.
- A driver recorded after the start (a promo, a first purchase) needs long format with `start`, `stop` columns and `CoxTimeVaryingFitter().fit(long_df, id_col='id', event_col='event', start_col='start', stop_col='stop')`. Each row holds the driver's value for that interval only.
- Perfect separation (a group with zero events) sends the HR to 0 or infinity with an interval of the same size; the table then shows a coefficient near 20 with p near 1. Merge the group or use the penalizer.

Worked case (computed example, seed 2, 500 clients, 221 events, true HR for plan 0.5 and for size 1.35):
- fitted HR for the cheaper plan 0.534 (95% interval 0.407 to 0.700); HR per SD of account size 1.360 (1.189 to 1.556).
- Proportional-hazards test p = 0.77 for plan and 0.56 for size, so no drift.
- Concordance 0.61.
- S(12) is 0.60 for plan 0 and 0.76 for plan 1 at average size.

Business uses: which onboarding steps cut churn, which post formats shorten time to a client's first lead, which profile fields predict a match lasting.

Report: events and n, each HR with interval and unit, the proportional-hazards test, concordance, and S(t) at one fixed time for two or three named profiles.
