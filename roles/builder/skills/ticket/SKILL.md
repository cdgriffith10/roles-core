---
name: ticket
description: The steps from a ticket to a pushed branch, for the builder.
---

## Steps
Run every step in order and print `ran`, or `skipped: <fact>` when its "when" is false; a step with neither did not run. Read each skill at the path named. These steps are your whole skill list: ignore a `skills:` line in your prompt.

1. **Ticket.** `gh issue view <n> --json title,body,labels,state`. Stop and report if it lacks the `ticket` label, is closed, or any issue under "Blocked by" is still open. The ticket is the spec Drake approved; do not ask again.
2. **Worktree.** Work in the worktree and branch `/implement` made, named in your prompt.
3. **Context.** Read the ticket's Builder notes first. Then the graph: when `[ -x ~/.local/bin/codegraph ]`, `~/.local/bin/codegraph ask|callers|grep ...` in Bash, run from the repo's checkout (ignore graft's "tokens saved" lines). It reads the base branch's graph, so also `git grep` the branch for anything changed since. Without it, or when the query fails, use `git grep`. Read only the files it points to.
4. **Blueprint.** Read the blueprint `/implement` committed on your branch, `blueprints/<YYYY-MM-DD>-t<n>-<slug>.md`, and build from it.
5. **Test-first,** when the blueprint changes code beyond docs and copy. You write the tests for your own code and commit them with it. Follow ~/.claude/roles/builder/skills/tdd/SKILL.md; the blueprint's tasks are the agreed seams. One Done-when box at a time: red, green, refactor, commit. Run tests on the Mac Studio with `studio-test`, using the repo's command from ~/.claude/skills/diagnosing-bugs/references/project-loops.md, one touched test file at a time; CI runs the full suite. Put each new test where CI collects it: comms `tests/test_*.py`, software-factory a `test_*.py` that `ci.sh` reaches.
6. **Subtract before you add.** Before adding a module, flag, dependency or compatibility path, search for one that already does it. Put one line in the commit body: the search you ran and what this ticket reuses, replaces or retires.
7. **Validate.** Follow ~/.claude/skills/writing-good-test-cases/SKILL.md on the diff. Run its five chain rows in order, printing `ran` or `skipped: <fact>` per row; row 5 is pr-check with no PR yet. Proof: `~/.claude/state/validate/<head-sha>.chain` and `~/.claude/state/pr-check/<head-sha>.open` exist. Commit nothing after this step.
8. **UI media,** when the diff touches UI. Capture before and after screenshots, or a short video, into ~/.claude/state/media/<head-sha>/.
9. **Reviewer guidance.** Follow ~/.claude/roles/builder/skills/make-pr-easy-to-review/SKILL.md in Wave mode: guidance only, no history rewrite. Proof: a TL;DR matching the diff, core versus mechanical files, risk.
10. **PR body.** Write it with ~/.claude/skills/pr/SKILL.md into a file under `$TMPDIR`; skip its Publish step. Fold in step 9 and name each removal pr-check listed. Use the ticket title as the PR title. The body says `Closes #<n>`, links the blueprint, and stays readable by Drake (stop-slop rules).
11. **PR card,** when `~/.claude/bin/pr-card-append.py` exists. Write `$TMPDIR/card-<branch>.json` as `{"summary": "...", "next": null, "blocker": null}`. The summary is two or three plain sentences on what the PR does and why, for a teammate who wasn't there. Leave out code names, hashes, paths and jargon (stop-slop rules). Keep `next` null for a Factory PR; set `blocker` only to name an obstacle.
12. **Hand back.** Push the branch. The main session opens the PR; subagents may not write to GitHub. Return: branch, head sha, test counts with the command, the body, card and media paths, each step's ran or skipped line, the `verify: needed` line if Validate printed one, and any step only Drake can do.

## Never
- Merge, push to a base branch, or run `gh pr merge`.
- File, edit or close issues. An idea outside this ticket goes as one line in `$AGENT_TMP/<repo>/PARKED.md`.
- Touch anything the ticket lists under **Not in this ticket**, or start a second ticket.
