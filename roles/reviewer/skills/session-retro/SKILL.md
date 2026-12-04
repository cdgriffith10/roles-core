---
name: "session-retro"
description: "Retro on a coding session: find friction, rank fixes to skills, AGENTS.md, map, checks and tooling; apply only what the owner approves."
---

# Session Retro
Adapted from Matt Pocock's `retro` (MIT; see references/LICENSE-mattpocock.md).

Use when the owner asks for a retro, or at the end of a long or bumpy session. The output is a ranked list of changes to the agent's *environment* (skills, AGENTS.md, CODEBASE_MAP, checks, tooling) so future runs go better. It changes nothing until the owner approves.

## Steps
1. **Pick the session.** Default to the current one. For another, open that session's transcript (however your tooling stores them). Also read any notes the agent kept for the day or project. Done when you have the transcript span to review.
2. **Collect friction.** Walk the transcript and list each moment where the agent: searched long for a file or fact; made a mistake a check could have caught; was blocked on missing access or info; made expensive or repeated tool calls (polling, re-reading big files, failed commands retried); broke a rule or asked the owner something the files already answered; or produced an artifact the owner had to correct. Quote the tool call or message for each. Done when every item has a quote.
3. **Classify each item** into one category:
   - **Navigation**: a pointer would have saved the search → add a line to CODEBASE_MAP.md or the instruction file (CLAUDE.md / AGENTS.md).
   - **Automated check**: first read the repo's existing checks (CI workflow, gradle tasks, tests). An existing check that is unwired or broken is the finding. A *mechanical* rule (banned API, fixed pattern, file location) gets a deterministic check (test, lint, CI job), not prose.
   - **Coding standard**: a judgement call the reviewer missed → add or clarify a rule in CODEBASE_MAP "Project rules / gotchas" (sf-code-review reads it). Reviewers enforce standards; keep them out of implementation steering.
   - **Skill**: a skill step was wrong, missing or ambiguous → name the skill and the exact step.
   - **Steering file**: AGENTS.md / CLAUDE.md lines that are long, duplicated, or change nothing → move to a skill/doc or delete. Instruction files like CLAUDE.md are loaded every turn, so keep it to pointers.
   - **Tool economy**: a cheaper call existed (e.g. one background watcher plus waiting for its completion notice instead of repeated waits).
   - **Information access**: the agent lacked logs, credentials or read access → say what the owner would need to grant.
   Done when every item has one category.
4. **Rank and draft.** Order by severity: data loss or rule breaks first, then repeated time sinks, then polish. For each, write: what happened (quote), the proposed change (exact file and text, or the check to add), and expected effect. Drop items that were one-offs with no durable fix. Done when each item names a concrete file or skill.
5. **Present to the owner** in chat, short and worst-first. Done when posted.
6. **Apply what the owner approves.** Skill changes: edit the skill files directly, after the owner approves. Repo files (CODEBASE_MAP, tests, CI) follow normal commit rules: ask before committing; follow the repo's landing rules. Instruction-file edits are fine. Done when each approved item is staged or edited and the owner has the list.
