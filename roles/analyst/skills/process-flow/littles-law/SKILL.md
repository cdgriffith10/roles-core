---
name: process-flow-littles-law
description: Modeling any pipeline through Little's law, WIP = throughput x cycle time. Boxes inside boxes, rework loops and visit counts, open-case bias, and the check against a case log.
---

Use this when Drake asks: how many items are in this pipeline, or how long does one take, when I only know one of the two? What does adding a step or a rework loop do to the total? Do my numbers agree with each other?

- Draw a box around the part you care about (the whole pipeline, one stage, the queue before a stage). Little's law holds for any box with a clear boundary: average count inside = arrival rate through it × average time inside. Count and time must use the same box.
- Solve for the one you cannot measure. Counts are cheap (a snapshot of open items), rates are cheap (completions per week), times need timestamps. WIP over TH gives CT.
- Throughput through a stable box equals the arrival rate. If completions run below arrivals over the window, WIP is growing and the law needs a window where it is flat.
- Chain boxes: CT of the pipeline is the sum over stages of (visits to the stage × CT per visit). WIP adds across stages. Stage WIP = TH × visits × CT per visit.
- Rework: if a share r of items return to a stage, visits to it are 1 / (1 − r), and that stage's load rises by the same factor. Check the stage utilization again after adding the loop; rework often moves the bottleneck.
- Time-average WIP over a window [T0, T1] is the sum over cases of their overlap with the window, divided by T1 − T0. Compute the overlap with `np.clip(start, T0, T1)` and `np.clip(end.fillna(T1), T0, T1)` in pandas.
- Open cases: dropping them cuts the average CT. Count them, and report CT with and without them. A window that ends mid-run leaves a few percent gap between WIP and TH × CT; widen the window until the gap closes.
- Gap larger than about 5% over a long window: missing states, cases that vanish without a close event, or a rate that drifts. Fix the log before modeling.
- Little's law gives averages. It says nothing about the spread of CT, so a 90th-percentile answer needs the case-level distribution.
- Check: compute WIP, TH and CT from the same log, and confirm WIP is within a few percent of TH × CT.

Worked case (ISYE 4112, ch0&1 slides, Little's law airline check-in; numbers as printed): 255 passengers checked in from 9 to 10 am, so TH = 255 per hour. The average number waiting was 35, so CT = 35 / 255 = 0.1373 hours = 8.24 minutes.

Course case 2 (ISYE 4112, ch2 slides, unbalanced CONWIP line; as printed): station times 1, 2 and 1 minutes, so T0 = 4 and the bottleneck rate is 1/2 job per minute. With one job in the line CT = 4 minutes and TH = 1/4 job per minute.

Computed example (pandas, seed 7, 400 tickets over 40 days, mean CT 29.4 hours): 43 tickets were still open at the cutoff. Finished-only CT is 28.0 hours, 5% low. Over hours 240 to 720, time-average WIP is 10.98 and TH × CT is 0.398 × 28.6 = 11.39, a 3.7% gap from window edges. A three-stage line with times 2, 6 and 1 hours, 20% rework into stage 2 (visits 1.25) and TH 0.5 per hour has CT = 2 + 1.25 × 6 + 1 = 10.5 hours and WIP = 5.25, of which 3.75 sits in stage 2.

The same method sizes client onboarding (signed to first post live), the approval queue for scheduled posts, matches waiting for a reply, and consulting proposals from draft to signature.

Report: the box, window, WIP, TH and CT with how each was measured, open cases and their effect, the Little check with its gap, and any rework or visit counts.
