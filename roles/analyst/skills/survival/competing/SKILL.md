---
name: survival-competing
description: More than one way for the event to happen. Cumulative incidence with Aalen-Johansen, cause-specific hazards, and why one minus Kaplan-Meier overstates a cause.
---

Use this when Drake asks: of the clients who leave, what share leave for price versus for a competitor, what is the chance of a cancellation by month 24 when upgrades also end the clock, which cause do drivers act on?

- Competing means one event removes the case from risk of the others: upgrade vs cancel, matched vs quit, hired vs withdrew. Code `event` as 0 for open, 1, 2, ... for each cause.
- Cumulative incidence of cause 1: `AalenJohansenFitter(calculate_variance=True, seed=0).fit(durations, event_codes, event_of_interest=1)`; read `.cumulative_density_`. The seed fixes the jitter that breaks ties between causes.
- Treating other causes as censored and taking 1 minus KM (`1 - kmf.predict(t)`) gives the chance of cause 1 in a world where the other causes cannot happen. It runs high. Use it only when that world is the question.
- Cumulative incidences of all causes plus the open share sum to 1 at every time. Check that sum.
- Drivers of one cause: fit a Cox model per cause, censoring the others (`CoxPHFitter().fit(df.assign(E=(df.cause==1).astype(int)), 'T', 'E')`). Each HR is a cause-specific hazard ratio. It says how a driver changes the rate of that cause, which can differ in sign from its effect on the cumulative incidence, since a driver that speeds cause 2 lowers cause 1's incidence.
- A cause that is rare early and common late (cancellations after a contract ends) needs the whole curve, not one summary number.
- Report both: cause-specific HR to explain, cumulative incidence to forecast.
- Compare groups on one cause with Gray's test (not in lifelines; say so and compare the incidence at fixed times with intervals instead), not a log-rank test.
- Small counts for a cause (under about 20 events) give wide, unstable curves; merge causes or report the counts alone.

Worked case (computed example, seed 4, 1000 users, true monthly rates 1/30 for cause 1 and 1/60 for cause 2, cutoff uniform on 0 to 36):
- 365 users end by cause 1, 181 by cause 2, 454 open.
- At month 24, Aalen-Johansen cumulative incidence of cause 1 is 0.478; the exact value is 0.466.
- One minus KM, censoring cause 2, gives 0.567, which is 10 points too high.

Business uses: a subscriber upgrades, downgrades or cancels, a scheduled post publishes, fails or is deleted, a lead books, declines or goes silent.

Report: counts per cause and open, cumulative incidence per cause at fixed times with intervals, the sum check, and the cause-specific HRs for the drivers Drake asked about.
