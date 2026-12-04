---
name: software-design-doctrine
description: Ground design decisions in the locked Ousterhout doctrine. Use for module boundaries, interface design, error handling, config params, ticket slicing, refactor-vs-debt, perf judgment, interface comments.
disable-model-invocation: true
---

Switches Drake ratified once so nobody re-litigates them per build. Single source of truth: vault `references/software-design/engineering-philosophy.md` (D0–D9). Match the situation, apply the switch; the table is self-contained — every switch states its own rule.

| Situation | Switch |
|---|---|
| Writing a spec | Provisional versioned module map (need-justified abstractions only) + critical-path-or-none marker. Boundary changes via the amendment path (pause slices → revise → migrate), never ad hoc. Inside a boundary: simplest design that passes the suite, no speculative structure. (D1, D9, B1) |
| Consequential decision (public/multi-consumer interface, persistence, concurrency/ownership, decomposition) | Design it twice — generate ≥2 genuinely different interface shapes (e.g., minimal 1–3 entry points vs. default-caller-optimized vs. extensible), compare on depth/leverage, locality, and seam placement, and lock one winner (or hybrid) with a recorded reason. Run inline during planning/blueprints; spawn parallel design sub-agents only in interactive design sessions. GATE 1 checks it. (D2) |
| Ticket creates a new module's interface | Promote to interface ticket: contract + core implementation + interface tests + first-consumer proof; interface comment FIRST. Slices fan out after; slices never redraw boundaries. (D1) |
| Touching any public interface | Comment to contract schema (behavior, in/out, side effects, errors, preconditions, limitations), legacy included. No implementation comments. (D3) |
| Judging a module, skill, or subagent | Depth = total caller burden vs functionality hidden; a one-line signature is evidence, not the verdict. Deletion test: if removing the module makes complexity vanish, it is a pass-through; if complexity reappears across N callers, it earns its keep. When deepening shallow modules, replace old shallow unit tests with interface tests rather than layering both. Small-for-small's-sake = classitis. Tiebreaker: communicate → once-and-only-once → fewest types → fewest functions. (D4, B1) |
| Does a test come first? | Beck's five triggers: unclear interface (design-twice, then test-first the winner) · suspected complexity · unusual behavior · bug isolation · pre-refactor without coverage. Legacy: tests on demand, never blanket backfill. (B2) |
| Sizing/queueing AFK work | Red/green feedback >24h ⇒ not AFK-eligible — route:human for decomposition. Agents may hand back an un-executable ticket; refusal is a feature. (B3–B4) |
| Code trips a red flag | Repair-in-place default; deferral needs a recorded reason + revisit condition, then auto-files `design-debt` (~1-in-6 wave slots; completed share is the metric). (D5) |
| Error handling | Outward/irreversible (send, publish, spend, delete) = fail-closed. Inside: define the edge case out of existence (unless callers need the error) → else return expected failures as values (Option/Result) to the boundary, where one aggregated harness handler aborts the request unit, cleans up, classifies, and resumes → process crash only for unrecoverable bugs/OOM (not resumable). Never catch-log-continue. (D8, overridden 2026-12-04) |
| New config parameter | Stated reason the system can't compute it; default-only params get a deprecation pass. State files need an owner + no grab-bag fields. (D7) |
| Performance question | Natural-efficiency norm everywhere; measurable budgets only on the marked critical path; N+1 / per-item / unbatched-LLM patterns file measurement tasks, not fixes. Cost-per-run counts as perf. (D9) |
| A test cannot get past a guard | A seam may inject data; it must never widen a production interface. No `skipSafetyCheck`-shaped parameter. Three legal moves: move the logic out from behind the check · swap the checker at the composition root · satisfy the guard. None available ⇒ design finding, not a fourth option. (TIER 1) |
| Reviewing a diff | Official 11 red flags + house flags (false abstraction, missing interface schema, unjustified config, grab-bag field, catch-log-continue, perf candidates). Merge = tests green + no NEW flags vs pre-change scan. (D3–D9) |

Deviations are legal with a recorded reason + revisit condition on the ticket/PR — gaming a gate to satisfy a rule that doesn't fit is the defect.
