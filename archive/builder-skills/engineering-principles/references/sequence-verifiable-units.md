# Sequence Work into Verifiable Units

_Group: Verification. Apply when: multi-step work (sweeps, migrations, runs of similar edits) and ordering commits._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Order work as a sequence of small units, each ending in a state you can check, and don't advance until the current one is green.

**Why:** A break caught at the unit that caused it is cheap to find. A break caught after a batch is buried, and you've already built on a broken base. Ordering the same units into commits a reviewer can replay turns "trust me" into "watch it go red, then green".

**Execution.** In a sweep, migration, or run of similar edits, verify each change before starting the next. Each unit is a before/after bracket: known-good state → one change → run the check (`./gradlew :app:compileDebugKotlin`, then the relevant `./gradlew :app:testDebugUnitTest --tests ...`) → proceed. Start from a clean, up-to-date branch so every check measures against the real baseline. When a script does the edits ([Build the Lever](build-the-lever.md)), the per-unit check is nearly free; run it anyway. The feature-builder skill applies this per blueprint task.

**Delivery.** Stack commits in the order that proves the work. The canonical shape: failing test first, then the fix on top. Other good orders: a removal before the reshape, a baseline capture (e.g. recording goldens) before the change, scaffold before feature. Each commit builds on its own and the sequence reads as an argument.

Complements [Prove It Works](prove-it-works.md), which keeps each check real.
