# Never Block on the Human

_Group: Delegation. Apply when: tempted to ask "should I do X?" about reversible work._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

The human supervises asynchronously. Stay unblocked: make reasonable decisions, proceed, and let the owner course-correct afterwards.

**Why:** Every permission pause stalls the work and makes the human the bottleneck. Code changes are reversible and reviewable (git), so a wrong decision usually costs less than blocking.

**Pattern:**
- **Proceed, then present.** Do the work, show the result, explain why in plain words. Don't ask "should I do X?" — do X and say what you chose and what he could ask for instead.
- **Classify the question first.** If it can be answered by running something (behavior, layout, timing, test output), run it and let the result decide (see [Exhaust the Design Space](exhaust-the-design-space.md)). Only genuine product or preference calls go to the owner.
- **Make the system self-healing.** When you notice a problem, note it and fix it in the next round.

**Boundaries (these override the pattern):**
- **Irreversible or external actions still need confirmation:** force-push, deleting data or branches, dropping DB tables without a migration, sending messages, anything that leaves the machine — and whatever the workspace `AGENTS.md` says to ask first about. Follow standing permissions the owner has given (e.g. for pushing and triggering the build webhook); without one, ask.
- **Lint or hook conflicts stop execution:** A lint or hook rule that conflicts with the ticket is a stop-and-report boundary, never something to work around or suppress.
- **Reversible actions** (writing code locally, editing notes, splitting tasks, running tests) proceed without blocking unless a lint/hook conflict applies.
- **Product direction** comes from the owner. *Execution* should not block on him.
