---
name: process-flow
description: Work flowing through steps and shared resources: cycle time, waits, bottlenecks, WIP, batching, sequencing, pooling.
---

These factory ideas hold wherever work enters, waits, gets worked and leaves. A station is any step where work waits for a resource: a person, team, machine, approval or system. Work in progress (WIP) is anything started and not finished. A setup is any switch between kinds of work, an outage any time a resource is unavailable. Unlogged queues hide in inboxes and backlogs; find the timestamps on either side.

- Rebuild the flow first: per case, an ID, timestamped states in order, and each step's resource. Count cases still open; dropping them makes recent cycle times look short.
- Split each case's time into work and wait, and map paths, loops and handoffs from the log, not the drawn process. Work split across teams waits at the merge for the slowest part; measure that wait.
- Check Little's law, average WIP equals throughput times average cycle time, over a window where the system neither fills nor drains; a gap points to missing states or open cases. Plot cumulative arrivals and completions: a backlog starts where the curves part, which a period total hides.
- Find the bottleneck by utilization, demand over capacity at each resource, counting repeat visits and rework. By the theory of constraints, exploit it (keep it busy, keep bad work from reaching it), subordinate other steps to its pace, elevate it, and find the next one. Gains elsewhere add cost and WIP, not throughput.
- Variability travels downstream, so trace a queue upstream to its cause. Queue time grows with variability, utilization (as u/(1-u)) and process time (Kingman); cutting variability can match adding capacity. At equal availability, rare long outages hurt more than frequent short ones.
- Critical WIP, bottleneck rate times raw process time, is the least WIP that keeps the bottleneck busy; beyond it, WIP adds only wait. Pull caps WIP; push releases work on schedule whatever the load. Where demand sets the pace, more capacity shortens cycle time and leaves throughput unchanged.
- Batching saves the provider setups and makes the client wait for the batch to form and finish. Count both sides.
- Where setup time depends on the prior job, sequence sets capacity. Build each resource's changeover matrix: the gap from one kind's end to the next kind's start, only where the next job was already waiting. Group kinds at the bottleneck, where setup is lost output; elsewhere idle time absorbs it. Kinds sharing a resource need one cycle that fits their work and setups.
- Each sequencing rule wins one measure, loses others, and is optimal only on one resource. Score an order end to end on flow time, worst lateness and count late; mean lateness lets early jobs cancel late ones.
- Pooling helps because means and variances add, so pooled spread grows slower than pooled load. Correlated demand erodes the gain; mixed job lengths can trap short jobs behind long ones.
- Plan for predictable variability (seasons, mix, schedules); buffer random variability with capacity, stock or time. Compare coefficients of variation only at one time bucket; longer buckets shrink them.
- For one queue's math, read the stochastic-models skill; for flows too tangled for formulas, the simulation skill.

Sub-skills. Read one at ~/.claude/roles/analyst/skills/process-flow/<name>/SKILL.md when its line fits the work, and not before. Worked cases come from Drake's ISYE 4112 notes.
- littles-law: how many are in the pipeline or how long each takes, with a step or rework loop added: boxes inside boxes, visit counts, open-case bias, the log check.
- finite-buffers: a cap on waiting room, blocked upstream or work turned away: M/M/1/b, Erlang B, buffer size against throughput, WIP and wait.
- batching: how many to do at once, how often to reorder: EOQ, setup against wait to fill, the capacity floor on batch size.
- sequencing: what order to do jobs in: SPT, EDD, Moore's algorithm, Johnson's rule, scored on flow time, lateness and count late.
