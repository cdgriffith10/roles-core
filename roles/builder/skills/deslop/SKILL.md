---
name: deslop
description: Remove AI-generated code slop from a branch diff and clean up code style. Use after implement on any branch an agent wrote, before make-pr-easy-to-review, a commit, or the verify seat.
disable-model-invocation: true
---

# Remove AI code slop

Check the diff against main and remove AI-generated slop introduced in the branch.

## Focus Areas

- Extra comments that are unnecessary or inconsistent with local style
- Defensive checks or try/catch blocks that are abnormal for trusted code paths
- Casts to `any` used only to bypass type issues
- Deeply nested code that should be simplified with early returns
- Other patterns inconsistent with the file and surrounding codebase

## Guardrails

- Keep behavior unchanged unless fixing a clear bug.
- Prefer minimal, focused edits over broad rewrites.
- Keep the final summary concise (1-3 sentences).

Port of pstack-claude 273d217 (cursor-team-kit lineage), unedited body. Model-invoked since 2026-09-03 (Drake: always on with implement and make-pr-easy-to-review); one description line per session.
