---
name: source-check
description: Verify a public benchmark, labelled set, paper or pre-AI repo before a study uses it as a source or cites its numbers. For the experimenter, analyst and ML roles.
---

A page found online is a lead. It becomes a source only after the checks below, and each answer carries the evidence level you reached:

- `ran`: you downloaded it, ran its grader or reproduced the number.
- `opened`: you opened the primary page, paper or repository and can quote it.
- `cited`: a search result, a summary or a finder's report. A check may not pass on `cited`.

Find leads through a `finder` subagent with a brief that names what to look for. Then open or run each lead yourself; a finder's report is `cited` until you do.

Answer each check in the source's row (sources.toml once microlab exists, sources.md in the study folder until then), with the quote or command behind it. Write "unknown" where you could not find out. Skip none in silence; mark a check that does not apply with the reason.

1. Data: can anyone download it, at a pinned version, under a stated licence? (`ran`)
2. Harness: does the source name the agent program and versions it ran under, and are they public and pinned? (`opened`)
3. Scorer: does scoring code ship with the source? (`ran`)
4. Reference answers: do the source's own solutions pass its grader on the Studio? (`ran`)
5. Do-nothing baseline: does an agent that does nothing score zero? (`ran`)
6. Isolation: can the agent reach the answer from inside the container, through later git history, visible grader tests or the network? (`ran`)
7. Replication: has anyone but the authors reproduced the headline number, or have we? Name who. (`opened`)
8. Harness match: were the published runs made under a harness other than ours? If so the published number is context, and our first pass sets the baseline. (`opened`)
9. Dates: print the source's date beside each model's training cutoff. (`opened`)
10. Leak: does any block's text name the source's tasks? (`ran`)
11. Known defects: weak tests, unsolvable tasks, label error, and who reported them. (`opened`)
12. For a pre-AI repo: is the pinned commit dated before 2021-06-29, and is the rule that builds tasks or labels from it written before any arm ran? (`ran`)

A second agent of your role runs the same checks without seeing your row. Diff the two rows field by field. Where they disagree on checks 1, 3, 4, 5, 6, 10 or 12, the source waits for Drake.

A source that fails 1, 3, 4, 5, 6, 10 or 12 is not used. A source that fails 2, 7, 8, 9 or 11 may be used with the failure printed on the study's readout.

A number from a paper enters a study as `assumed` with its citation, never as measured, until one of our own runs has produced it.
