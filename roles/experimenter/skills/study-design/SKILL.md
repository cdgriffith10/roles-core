---
name: study-design
description: Build the test study for a change to an instruction file, script or classifier prompt: the behavior, the benchmark, the splits, the noise band and the accept rule, before any arm runs.
---

Read ~/.claude/roles/experimenter/skills/experiment-design/SKILL.md first. This adds what a study needs when the thing under test is agent context, a harness script or a prompt.

Write study.md with these parts, in this order, and stop for Drake after each one he has not yet settled.

1. Behavior. Name the one behavior the target is meant to move, as a rate you can count per trial: defects caught, clean PRs blocked, duplicated code consolidated, sessions ended unfinished, tickets routed right. Task accuracy is the guardrail, never the only metric. Log tokens per trial beside it.
2. Source. Two kinds count (Drake, 2026-11-25): a public benchmark from ~/.claude/roles/experimenter/benchmarks.md whose grader counts that behavior, or a public repo written without AI tools, pinned to a commit dated before 2021-06-29, whose human code stands as the reference. For a reviewer or classifier it must hold items where the right answer is "do nothing" (clean PRs, out-of-scope tickets), so false blocks are counted apart from catches. Never build tasks from Drake's repos or the factory's history. When no public set counts the behavior and no pre-AI human repo can stand as the reference, read ~/.claude/roles/experimenter/skills/label-set/SKILL.md and build the labels by it.
3. Task audit. Run the unchanged arm 3 times per task. Keep every task in the verdict, including those that pass all 3 or fail all 3, since dropping by the unchanged arm's own results biases full against bare (microlab SPEC, section 13). Print the discordant count; the lab stops a study at look 1 when that count falls below dry check D02's floor. Open each all-fail task, since many are broken. The baseline should sit between 30 and 70 percent.
4. Splits. Seed a split into dev and held-out, stratified by repo or task family. Iterate on dev only. Read held-out once, for the verdict. Name one second benchmark for the transfer check.
5. Noise band. Run the unchanged arm twice on dev, as two identical arms. Delta is the spread between them. Never choose delta, and never lower it. If the two differ by more than chance allows, the readout is "fix the setup".
6. Visibility gate. Run dev with the whole target removed. If the score and the behavior rate both stay inside delta, this benchmark cannot see the target: pick another benchmark or a larger target, and test no part of it.
7. Unit. Split the target into blocks that each do one job (a section, a rule with its reason, a tool, a script stage). Test blocks and stated mechanisms. Log whether each block fired in each trial; a block that never fired is unresolved. A single sentence is tested only when it names a behavior and a predicted rate, the way an addition does.
8. Verdict rule, in words and in code, one of three per block. Keep: the interval of its gain clears zero. Cut: the loss from removing it is shown smaller than the margin. Unresolved: neither; it stays, and a retest pools units from a second public source. Length or cost never settles a result inside the band. A kept gain must cost less in added tokens than the plan's price per point. Value per word is the change in the behavior rate divided by the words added.
9. Verdict. Final file against the original on held-out: paired per-task differences, the study file's pass count per task, bootstrap over tasks with 10,000 resamples, clustered by repo or family. Confirm each cut on the model the file ships to.
10. Environment. The lab's defaults set the container, timeouts and error handling; change one only with a reason in the study file.
11. Leak check. Reject any candidate text that names a benchmark, a task or a repo from the study.

Once microlab exists (`~/code/microlab`), write the study as study.toml and run `lab check <study>` until it passes, then ask Drake for the cap and `lab run`. When a check fails, fix the study and leave the check alone; a rule the checks lack goes into microlab as a new check, and this file gains no new rule.

`lab plan` writes needs.json. Put its `asks` to Drake first (the dollar value of a solved task, the source of tuning units). When the study has a measured, tuned or fitted number, hand the file to the analyst, and after it the ML role; they return the list of prerequisite studies. Run the ones Drake keeps before the main study. The lab refuses the main study until they are done.

Size the study from delta before spend: with n dev tasks and per-task standard deviation s of the paired difference, the smallest gain you can see is about 2.8 x s / sqrt(n). If that is larger than the effect worth acting on, pick a cheaper benchmark with more tasks or a larger target. Do not run it anyway.
