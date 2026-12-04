---
name: "engineering-principles"
description: "Index of 24 engineering principles (design, types, testing, verification); consult at the start of non-trivial coding and before declaring done."
---

# Engineering Principles
Adapted from pstack by Lauren Tan (MIT); see references/LICENSE-pstack.md.

24 short engineering principles that shape decisions while you code. This file is the index; each full principle (with Kotlin/Android examples) is in `references/<slug>.md`.

**Consult this skill** at the start of any non-trivial coding task (feature, refactor, migration, bug hunt, test work, design choice) and again before you say the work is done. Skip it for trivial edits you can check at a glance. Companion skills (blueprint-architect, feature-builder, verification-auditor, sf-code-review) say *what* to do; these principles shape *how* you decide.

## Index

| Principle (`references/<slug>.md`) | Group | Rule | Apply when |
|---|---|---|---|
| `laziness-protocol` | Core | Most result, least code: prefer deletion, smallest diff, flat calls | Refactoring, sizing a diff, tempted to add a layer or thread a new value through every layer |
| `foundational-thinking` | Core | Data shape first; scaffold (harness, shared types) before features | Before writing logic; ordering phases; deciding what concurrent code shares |
| `redesign-from-first-principles` | Core | Rebuild as if the new requirement was there from day one | Fitting a new requirement into an existing design |
| `attack-the-premise` | Core | After repeated failures, question the shared assumption; take a census first | 2+ fixes with one premise failed the same check |
| `subtract-before-you-add` | Core | Remove dead weight first, then build | Ordering an addition, refactor, or rewrite |
| `minimize-reader-load` | Core | Fewer layers to trace, less state to hold | Code is hard to follow; reviewing structure |
| `outcome-oriented-execution` | Core | Aim for the verified end state, not smooth throwaway steps | Planned rewrites/migrations with phases |
| `experience-first` | Core | User delight over implementation convenience; ship less, better | Product, UX, or scope trade-offs |
| `exhaust-the-design-space` | Core | Build 2-3 truly different options, compare, then commit | Novel UI or architecture with no precedent in the app |
| `build-the-lever` | Core | Write the script/codemod/test that does or proves the work | Any non-trivial edit, migration, analysis, or check |
| `model-the-domain` | Architecture | Encode the domain in a structure (sealed state, table, reducer), not scattered ifs | Stateful logic; growing when/if chains; booleans kept in sync |
| `boundary-discipline` | Architecture | Validate at the edges (external APIs, model replies, stored settings, request input); trust types inside; pure logic | Wiring validation, error handling, adapters |
| `type-system-discipline` | Architecture | Illegal states can't be built; small value types; no unchecked nulls; exhaustive matches | Designing types or signatures |
| `make-operations-idempotent` | Architecture | Running twice or after a crash ends in the same state | Imports, syncs, saves, migrations, scripts, retries |
| `migrate-callers-then-delete-legacy-apis` | Architecture | Move all callers and delete the old API in one wave | New internal API while old callers exist |
| `separate-before-serializing-shared-state` | Architecture | Remove the shared write target before reaching for locks | Coroutines, sub-agents, or scripts may write the same thing |
| `prove-it-works` | Verification | Check the real thing (tests ran, screen shows it, device log), not proxies | Before saying done |
| `fix-root-causes` | Verification | Reproduce, ask why until the cause, no silencing guards | Debugging |
| `sequence-verifiable-units` | Verification | Small units, each checked green before the next; commits tell the story | Multi-step work; ordering commits |
| `test-behavior-not-implementation` | Verification | Assert literal observable results; would it pass if code returned null? | Writing, changing, or keeping a test |
| `explain-the-number` | Verification | Name what limits a number and rule out it measured something else | Reporting a timing, speedup, test count, or result |
| `guard-the-context-window` | Delegation | Send bulky output to isolated sub-agents or filter it; keep summaries | Big logs, big files, repeated reads, fan-out |
| `never-block-on-the-human` | Delegation | On reversible work, proceed and present; ask only for product or irreversible calls | About to ask "should I do X?" |
| `encode-lessons-in-structure` | Meta | Turn a repeated instruction into a type, test, lint, or script | Same correction or instruction a second time |

## Steps

1. **Classify the task and pick principles.** Match the task against the "Apply when" column. Usually 2-5 rows apply; always include Prove It Works for anything you'll call done. Debugging adds Fix Root Causes; any new or changed test adds Test Behavior, Not Implementation; new or changed types or signatures add Type System Discipline.
   Done when you've written down the list of chosen principles (in your notes or plan) with one line each on why it applies.

2. **Read the chosen references in full.** `read` each `references/<slug>.md` you picked. Don't work from the one-line rule in the table.
   Done when every principle on your list has had its reference file read in this session.

3. **Name the data shape before writing code** (Model the Domain, Foundational Thinking). For any code, write down the core types or state it adds or changes (entity, sealed UI state, value class, table) and the structure that organizes them. If the change touches a Room entity, note the migration it needs.
   Done when the data shape is written in your plan or blueprint before the first code edit.

4. **Apply the principles while working, at these checkpoints:**
   - About to add a layer, wrapper, or new parameter threaded through every layer → Laziness Protocol / Minimize Reader Load.
   - About to edit many similar places by hand → Build the Lever.
   - Second fix based on the same assumption just failed → stop; Attack the Premise.
   - About to ask the owner a question → Never Block on the Human (classify it first; run an experiment if one can answer it).
   - Same instruction or correction showing up again → Encode Lessons in Structure.
   - Work splits across sub-agents → Separate Before Serializing Shared State and Guard the Context Window.
   Done when each checkpoint you hit has a recorded choice (what you did differently), or none were hit.

5. **Before declaring done, run the Verification group.**
   - Prove It Works: run the build or typecheck and the test commands from the repo's AGENTS.md/CLAUDE.md, the Testing section of `CODEBASE_MAP.md` or the repo's CI script (run suites on the Mac Studio with `studio-test`, see the studio-ci skill); confirm the relevant tests ran and count them; for visual changes, look at the screenshots.
   - Test Behavior, Not Implementation: for each new or changed test, ask "would this still pass if the code returned null/empty?" Fix or delete any that would.
   - Explain the Number: any reported number has a run count and a named limiter.
   Done when the check commands have been run and you have their key output lines to quote, and every new test passes the null-return question.

6. **Report in plain language.** For each principle that shaped a decision, name it and the specific choice it changed (e.g. "Model the Domain: used one `ScanState` sealed type instead of three booleans, so impossible combinations can't happen"). Cite only principles whose reference you read in this session. Plain words: the owner is new to AI agents.
   Done when the report lists each principle used and the decision it changed, plus the verification evidence from step 5.

## Rules

- Don't apply all 24. Pick the few the triggers point to; more is noise.
- Never cite a principle you didn't read in full this session.
- Principles serve the task. When one fights a clear requirement or the codebase's established pattern, follow the requirement and say why.
- Safety rules beat Never Block on the Human: irreversible or external actions (force-push, deleting data, sending messages, anything `AGENTS.md` says to ask about) still need the owner's OK unless he has given standing permission.
- "Different perspectives" means 2-3 isolated sub-agents (the Agent tool, fresh context, never more than 3 at once) each given a different lens, not different models. Cheap models gather and build; the strongest model judges and decides.
- If a principle proves wrong or incomplete for this project, propose the fix (edit the skill, with the owner's approval) instead of silently ignoring it.
