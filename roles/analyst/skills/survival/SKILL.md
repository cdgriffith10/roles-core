---
name: survival
description: Time until an event, when some cases haven't had it yet. Durations, churn, failure, time to close.
---

- Define the clock: what starts it, what event stops it, and what leaves a case still open (censored) when the data ends. Keep open cases in. Dropping them or filling in an end date makes durations look shorter than they are.
- Check when each case entered the data. Cases that appear only after surviving a while (left truncation) need their start handled, or the early risk looks too low.
- Plot the survival curve (Kaplan-Meier) before you model. Read the median and other percentiles from it; a mean over closed cases alone is biased.
- Compare groups with a log-rank test. Model drivers with Cox regression, and check that each driver's effect holds steady over time (proportional hazards). Where it drifts, split the time axis or stratify.
- Read the shape of the hazard. Falling risk points to early failure, flat risk to chance, rising risk to wear-out, and each calls for a different fix.
- A driver that changes over time may use only what was known at that time. A value recorded later leaks the outcome into the driver.
- When one kind of event rules out the others, treat them as competing risks. Plain censoring overstates each one's chance.
- When events repeat for the same unit, or units share a source, model the repeats and the shared source (frailty or clustered errors) so the intervals stay honest.
- Report in the duration units Drake uses, with intervals, and give the share of cases still open.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/survival/<name>/SKILL.md when its line fits the work, and not before.
- kaplan-meier: how long do cases last, and do groups differ: survival curves, medians, restricted mean, log-rank test.
- cox: which drivers speed or slow the event: hazard ratios, proportional-hazards check, strata, time-varying drivers.
- parametric: is risk falling, flat or rising, and what lies past the data: exponential, Weibull, log-normal fits, AIC, accelerated failure time.
- competing: the event has several causes that exclude each other: cumulative incidence, Aalen-Johansen, cause-specific hazards.
