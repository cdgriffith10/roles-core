---
name: matching-scheduling
description: Rosters, shifts and time slots under many yes-or-no rules. OR-Tools CP-SAT with coverage rows, run-length limits, no-overlap intervals, and relaxing rules when the model is infeasible.
---

Use this when Drake asks: can we staff every day under these rules? Can these jobs fit without overlapping? Which rule makes the schedule impossible?

- Start from feasibility. Many schedules ask only for a plan that obeys every rule; add an objective only after one exists.
- Variables: `m.NewBoolVar` per person per day (works or not), or `m.NewIntVar(lo, hi, name)` for a start time. Rules are `m.Add(...)` rows over those variables, written as linear sums.
- Coverage: `m.Add(sum(w[s][d] for s in staff) >= need)` for each day. Limit on days per person: `m.Add(sum(w[s]) <= maxdays)`. Run limit: for each window of consec + 1 days, the sum is at most consec.
- Jobs on one resource: `m.NewFixedSizeIntervalVar(start, duration, name)` for each job, then `m.AddNoOverlap(intervals)`. Link lateness to start with `late >= start + duration - due` and minimize the sum.
- Solve with `cp_model.CpSolver()`. Set `parameters.max_time_in_seconds` and `parameters.random_seed`, then read `StatusName(status)`: OPTIMAL, FEASIBLE (a plan with no proof), INFEASIBLE or UNKNOWN. Report which.
- Infeasible: rebuild with one rule relaxed at a time and list which relaxations restore feasibility. Several rules often overlap, so one relaxation alone may fail. Show Drake every combination you tried.
- To see how short you fall, make coverage soft: add a shortage variable per day, `sum(w) + short[d] >= need`, and minimize total shortage.
- CP-SAT takes integers only. Scale half-hours or cents to whole numbers.
- Equal-quality schedules are everywhere. Fix the seed, say the tie-break, and do not promise that a re-run gives the same roster.
- Verify the solution in plain Python against each rule written apart from the model. A bug in the model passes the model's own check.
- Use scipy `milp` instead when every rule is linear and the question is cost, with no ordering or no-overlap rules.

Computed example (roster): 4 staff, 7 days, each person works at most 5 days and never 3 days in a row.
- Need 2 per day: OPTIMAL. Need 3 per day: INFEASIBLE, since 21 shifts exceed the 20 available (the run rule alone caps each person at 5).
- Relaxing one rule fails: 6 days per person with the run rule intact is infeasible, and a run of 3 with 5 days per person is infeasible. Relaxing both (6 days, runs up to 3) is OPTIMAL. A fifth staff member with the original rules also works. With soft coverage the best plan is short by 2 shifts in total.

Computed example (no overlap): jobs of 3, 2 and 4 hours due at hours 6, 4 and 9 on one account. CP-SAT returns starts 2, 0 and 5 with zero lateness.

The same models schedule posts so no client gets two in one slot, assign consultants to coverage hours, or space campaign launches.

Report: the rules in words (hard or soft), status, the plan, which relaxations restored feasibility, and the seed.
