---
name: trailhead
description: Before charting a way, check whether it is already charted, and whether the next one will cost the same. Runs a prior-art preflight across the vault and every local repo, refuses to let costly work start until each hit has been dispositioned, then forces the N+1 question in writing. Use before any experiment, harness change, mechanism, or investigation whose value depends on being new, and before shipping any fix that lives in exactly one repo.
disable-model-invocation: true
---

Trailhead is the step before wayfinding's first step: proving the way is not already charted.

```
~/.Codex/skills/trailhead/preflight.sh "<subject terms>"
```

**1. Name the subject** — one line, the claim or work unit whose novelty matters, never a project label ("completion gate for worker diffs", not "pathway work").

**2. Run the preflight; read what it says about itself.** It prints which sources executed, files inspected, and any degraded/skipped arm before any hit count. A search that did not run is not a search that found nothing; zero hits from a non-executed search is a HALT, not a pass. It searches file content and names, tracked and untracked, across THREE roots: the vault, every checkout under `~/code`, and `~/.Codex` (the working tree of `drakegriffith/Codex-harness`, scanned through the git arm). Do not "simplify" the roots back to two, and do not let `~/.Codex` stop being a git repo — losing the git arm drops it to the weaker whole-tree rg sweep (reported as an explicit DEGRADED block, with Codex state dirs excluded). Sibling clones of one remote are deduped by repo-relative path. Known limit, asserted in `--self-test`: a file whose only signal is a name matching a single subject term is below the coverage floor and not reported.

Prove the gate can still fail: `preflight.sh --self-test` prints its own expectation count — read that, never a number pinned in prose. The scope-roots arms have a mutation-proven control, `preflight-scope-roots-control.sh` (0 pass, 1 fail, 2 could-not-run — which is NOT a pass); it recovers the pre-fix revision by walking history for the first commit lacking `TRAILHEAD_CLAUDE_ROOT` and requires that old code to reproduce the READY-over-invisible-prior-art defect.

**3. Disposition every hit** — one line each naming which it is and what changes in the planned work: **adopts** (work cancels or shrinks to wiring) · **extends** (say what is genuinely added) · **replicates** (say why the redo is worth the cost) · **challenges** (say what evidence would settle it) · **unrelated** (say what distinguishes it, specifically). There is no "supersedes" — declaring prior work obsolete before producing anything is a self-issued waiver.

**4. Halt** if a relevant hit is unaccounted for or a required search did not execute. Halting is the tool working, and a halt is never rendered as a pass. A dispositioned hit — even "challenges" — is not a halt.

**5. Then ask the N+1 question, in writing, in the same artifact:** *does connecting the NEXT repo, client, or vertical cost another ten issues?* If yes, the build is tuition, not a fix. One written line: **pipe** (one central implementation, each target pins it, a `doctor` answers "is target N wired?" by content hash, never a self-reported stamp) or **band-aid** (a copy — say so, and say what makes the copy correct here). The load rating is the whole judgment: centralize a rule ACROSS targets; never DRY it INTO the thing it judges — a checker and its worker stay two implementations forever, because there the duplication IS the control. Count the SUBJECTS of a rule with a stated enumerator before counting copies (a grep inflates the count with sibling rules; repositories are not checkouts, worktrees are not repos). The full rule lives in `~/.Codex/docs/reference/Codex-full-2026-08-21.md`, "Abstract the fix — a patch in ONE place is a TELL"; where the two disagree, that file wins.

**Dispositions go into the artifact the work produces** — commit body, issue, or node — never a chat message. Why this exists: measured 2026-08-12, both same-day duplicate-work incidents failed upstream of any query (retrieval found 10/10 targets); this is a precondition, not a search improvement. Detail: `[[2026-08-12-duplicated-work-incident]]`, `[[19-harness-overproduction-case-study]]`.
