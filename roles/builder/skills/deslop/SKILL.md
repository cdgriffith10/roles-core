---
name: deslop
description: Remove AI-generated code slop from a branch diff and clean up code style. Use after implement on any branch an agent wrote, before make-pr-easy-to-review, a commit, or the verify seat.
disable-model-invocation: true
---

# Remove AI code slop

Check the diff against main and remove AI-generated slop introduced in the branch.

## Focus Areas

- Extra comments that merely echo code or restate identifiers — **keep** mandatory D3 public interface contracts, `builder-model` data-member noun/unit/bound comments, `// SAFETY:` proofs, and non-obvious bug-fix `why` comments
- Defensive checks or `try`/`catch` blocks inside trusted pure-core code paths — **keep** edge boundary parsers and single-call `try` wrappers around throwing external libraries
- Unnecessarily nested branching that obscures control flow (while respecting Tier 0 Python `PLR0911` `max-returns = 4` and expression-oriented TS/JS core rules)
- Other patterns inconsistent with the file and surrounding codebase

## Guardrails

- Keep behavior unchanged unless fixing a clear bug.
- Prefer minimal, focused edits over broad rewrites.
- Keep the final summary concise (1-3 sentences).

Port of pstack-claude 273d217 (cursor-team-kit lineage), adapted for Drake's 3-tier builder stack (Tier 0 linters already block `any`/type escapes). Invoked explicitly by `ticket/SKILL.md` / `writing-good-test-cases`.
