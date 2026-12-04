# Make Operations Idempotent

_Group: Architecture. Apply when: designing commands, lifecycle steps, imports, syncs, or loops that run amid crashes and retries._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Design operations so they reach the correct state no matter how many times they run or where they start from. Every state-changing operation should answer: "What happens if this runs twice? What if the previous run crashed halfway?"

**Why:** Android kills processes, users rotate screens and double-tap buttons, networks fail mid-request, and scripts get rerun. If leftover partial state changes the next run's outcome, every restart becomes a debugging session.

**The pattern (Android/Room flavor):**
- **Upsert, don't blindly insert:** `@Upsert` or `OnConflictStrategy.REPLACE`/`IGNORE` keyed on a natural key (e.g. `bggId`) so re-importing a game doesn't duplicate it.
- **Wrap multi-step writes in `@Transaction`/`withTransaction`** so a crash leaves all-or-nothing.
- **Convergent sync/import:** the shelf scanner or "Refresh from BGG" should be resumable — scan existing state, skip what's done, fix what's stale.
- **Guard UI actions:** a double-tap on "Save play" must not log two plays (disable while saving, or dedupe by key).
- **Content-based cleanup:** compare by content, not creation order.
- **Self-healing locks/scripts:** detect stale locks (e.g. by PID); scripts like the build webhook trigger should be safe to rerun.
- **Migrations:** each Room migration should do exactly one version step; use `IF NOT EXISTS`-style SQL where it makes a partial failure recoverable.

**The test:**
1. What happens if this runs twice in a row?
2. What happens if the previous run crashed at every possible point?
3. Does re-running reach the same end state?

If any answer is "it depends on what was left behind", the operation needs a reconciliation step.
