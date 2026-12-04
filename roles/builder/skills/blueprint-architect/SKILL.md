---
name: "blueprint-architect"
description: "Plan one ticket before coding: turns a ticket plus the repo's code graph into a committed blueprint with layered changes, ordered tasks, acceptance criteria."
---

# Blueprint Architect

Turn one ticket into a written implementation plan before any code is changed. `/implement` runs this on the strongest model, in the worktree it made, after `route.py` starts the ticket and before the builder starts.

## Steps
1. **Load the graph.** When `[ -x ~/.local/bin/codegraph ]`, run `~/.local/bin/codegraph callers|ask|grep ...` from the repo's checkout to find the layers, callers and interfaces the change touches. It reads the base branch's graph, so also `git grep` the branch. Without it, or when the query fails, find them with `git grep`. Done when you know every caller of the code you will change.
2. **Pin down the ticket.** The ticket is the spec and Drake approved it. Restate it in one or two sentences and list the user-visible behavior. Record any choice it leaves open under "Assumptions"; ask nobody. Done when the scope is unambiguous.
3. **Read only the affected files.** Use the graph to choose the screens, ViewModel functions, repository/DAO methods, entities and API clients involved. Read those files in full and read nothing else. Done when every file the change touches has been opened.
4. **Design the change**, layer by layer:
   - Data: new or changed entities and fields, the DAO queries, and the database version bump with a migration for every schema change
   - Logic: the repository and ViewModel functions to add or change
   - UI: the screens and components to add or change, plus navigation routes
   - External calls: API clients. Respect the project rules the repo records, such as rate limits and fallback rules
   Done when each layer reads "none" or lists concrete file + symbol names that exist in the graph or are clearly marked NEW.
5. **Write the blueprint** to `blueprints/YYYY-MM-DD-t<n>-<slug>.md` using `templates/BLUEPRINT.md`. Never overwrite an existing file in `blueprints/`. Number the ordered task list so that each task leaves the app compiling. Its acceptance criteria are the ticket's **Done when** boxes, word for word. List each step left to an agent and the judgment it needs; a step with no judgment to name becomes code. Done when the file exists and every task names its files and has a check.
6. **Hand off.** Commit the blueprint on the branch and do not push. Return its path, the commit sha, the assumptions and the risks. Done when the commit exists.

## Rules
- Models: this plan is a judgement, so write it on the strongest model. Gathering reads for it may go to cheaper sub-agents (Agent tool `model: "sonnet"` or `"haiku"`), but you decide what the plan says.
- Plan only: do not edit source files in this skill.
- Only reference symbols that exist in the graph or the files you read; mark new symbols NEW.
- A schema change without a migration step is a blocking defect in the blueprint.
- If a file you plan to change is larger than about 600 lines, name the section you will edit and say whether to split the file first.
