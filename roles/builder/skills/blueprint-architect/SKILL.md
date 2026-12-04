---
name: "blueprint-architect"
description: "Plan one ticket before coding: turns a ticket plus the repo's code graph into a committed blueprint with layered changes, ordered tasks, acceptance criteria."
---

# Blueprint Architect

Turn one ticket into a written implementation plan before any code is changed. `/implement` runs this on the strongest model, in the worktree it made, after `route.py` starts the ticket and before the builder starts.

## Steps
1. **Load the graph.** When `codegraph` is available, run `codegraph callers|tests|skeleton|deps|blast|card` from the repo's checkout (it answers from your own branch's graph, your edits included). When unavailable or a query fails, fall back to `git grep`. Done when you know every caller of the code you will change.
2. **Pin down the ticket.** The ticket is the spec and Drake approved it. Restate it in one or two sentences and list the user-visible behavior. Record any choice it leaves open under "Assumptions"; ask nobody. Done when the scope is unambiguous.
3. **Read only the affected files.** Use the graph to choose the types, core functions and edge code (storage, API clients, screens, commands) involved. Read those files in full and read nothing else. Done when every file the change touches has been opened.
4. **Design the change**, layer by layer:
   - Types: new or changed data types and the states each one allows
   - Core: the pure functions to add or change, each with its signature
   - Edge: the code that reads or writes — storage (with a migration for every schema change), external calls (respecting the rate limits and fallback rules the repo records), screens, commands, and routes
   - **Doctrine checks:** Apply `software-design-doctrine` before locking: Design It Twice (D2) for consequential seams/persistence/concurrency, D8 aggregated error boundary & outward fail-closed, D9 critical-path marker, and the 2-caller rule (no speculative generics or layers).
   Done when each layer reads "none" or lists concrete file + symbol names that exist in the graph or are clearly marked NEW.
5. **Write the blueprint** to `blueprints/YYYY-MM-DD-t<n>-<slug>.md` using `templates/BLUEPRINT.md`. Never overwrite an existing file in `blueprints/`. Number the ordered task list so that each task leaves the app compiling. Its acceptance criteria are the ticket's **Done when** boxes, word for word. List each step left to an agent and the judgment it needs; a step with no judgment to name becomes code. Done when the file exists and every task names its files and has a check.
6. **Hand off.** Commit the blueprint on the branch and do not push. Return its path, the commit sha, the assumptions and the risks. Done when the commit exists.

## Rules
- Models: this plan is a judgement, so write it on the strongest model. Gathering reads for it may go to cheaper sub-agents (e.g., Carbon/Sonnet or Hydrogen/Haiku), but you decide what the plan says.
- Plan only: do not edit source files in this skill.
- Only reference symbols that exist in the graph or the files you read; mark new symbols NEW.
- A schema change without a migration step is a blocking defect in the blueprint.
- If a touched file mixes unrelated responsibilities or exposes a shallow/bloated surface (depth over raw line count per D4), name the cohesive seam to extract first rather than splitting by line count alone.
