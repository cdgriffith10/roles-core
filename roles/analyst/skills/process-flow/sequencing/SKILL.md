---
name: process-flow-sequencing
description: Choosing the order of jobs on one resource or two in a row. FIFO, shortest-time-first, earliest-due-date, Moore's algorithm for fewest late jobs, and Johnson's rule for the shortest finish on two stages.
---

Use this when Drake asks: in what order should we do these jobs? How do we finish the most on time? Which order clears the whole batch soonest? What does first-come-first-served cost us?

- Name the goal first, because each rule wins one measure. Average flow time (mean completion minus arrival): shortest processing time (SPT). Worst lateness and max tardiness: earliest due date (EDD). Fewest late jobs: Moore's algorithm. Total time for all jobs across two stages: Johnson's rule.
- Static setting (all jobs here now, no arrivals): flow time F_j = completion c_j. Lateness L_j = c_j − d_j, tardiness T_j = max(0, L_j). Score every candidate order on mean F, mean T, max T and the count with T above 0.
- SPT cuts mean flow time and can push long jobs far past their due dates. Mix it with a cap on age if long jobs are real clients.
- EDD minimizes max lateness. Break due-date ties by a fixed rule and say which; the tie rule moved mean F by 0.3 in the printed case.
- Moore: take EDD order, find the first late job, drop the longest job among those up to and including it to the tail, recompute, and repeat. It gives the fewest late jobs, and the dropped jobs finish last.
- Johnson for two stages in the same order: put jobs with t1 at most t2 first, in ascending t1; the rest after, in descending t2. In Python: `A = sorted([j for j in jobs if t1[j] <= t2[j]], key=lambda j: t1[j])`, and `B` is the rest sorted by `-t2[j]`. Makespan: run a = a + t1[j]; b = max(b, a) + t2[j].
- Prove the rule on your data: for 8 jobs or fewer, `itertools.permutations` finds the true best by brute force.
- These rules assume one resource, known times, no arrivals mid-run. With arrivals, due dates and changeovers together, use a solver or the simulation skill, and say what it assumes.
- Sequence matters only at the bottleneck. Elsewhere, idle time absorbs a poor order.
- Trap: mean lateness lets early jobs cancel late ones. Report tardiness and the count late.

Worked case (ISYE 4112, ch6 slides, Dispatching Example; inputs as printed): repair jobs with times 6, 11, 8, 9, 2, 4 and due 16, 24, 16, 32, 32, 40.
- Printed table (Avg F, Avg T, Max T, # late): FIFO 26.33, 2.5, 9, 3. EDD 25.83, 1.2, 4, 3. SPT 18.2, 3.3, 16, 2. Moore 23.2, 2.7, 16, 1.
- Rerun in Python: all rows match. EDD matches only when the 16 and 16 tie sends job 1 before job 3; sending job 3 first (longer job first) gives Avg F 26.17. Brute force over all 720 orders confirms 1 late job is the minimum.

Course case 2 (ISYE 4112, ch6 slides, Machine Scheduling Example; inputs as printed): three jobs, stage 1 times 5, 3, 3 and stage 2 times 2, 4, 4. FIFO finishes at 16. Johnson's rule gives order 2, 3, 1 and a finish at 13, which brute force confirms is the best.

Computed example (numpy seed 4, 7 jobs): Johnson finishes at 57 against 64 in job-number order, equal to the brute-force best of 57.

The same rules order a design queue across clients (stage 1 draft, stage 2 review), scheduled content with deadlines, matching review tasks by effort, and consulting deliverables due at different dates.

Report: the goal chosen, times and due dates with their source, a table of each rule's mean F, mean T, max T and count late, the order picked and why, and the brute-force check.
