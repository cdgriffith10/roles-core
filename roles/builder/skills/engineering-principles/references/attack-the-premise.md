# Attack the Premise

_Group: Core. Apply when: two or more fixes that share one premise have failed the same check._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When two or more fixes that share one premise have failed the same check (same test, same crash, same symptom on the device), suspect the premise, not the fixes.

**Why:** Each failure under a shared premise is evidence about the premise.

**Pattern:**
- **Write the premise down.** The premise is the one sentence every failed fix assumed (e.g. "the list flickers because recomposition is too frequent").
- **Take a census before the next fix.** Count the imbalance per actor: which screens, which DAOs, which coroutines, which games/rows hold the problem. The census shows *who* holds the imbalance, not how large it is. Write it as a rerunnable script or test per [Build the Lever](build-the-lever.md).
- **Read the skew.** If the same few actors hold most of the imbalance on every run, something assigns them that role. Find what assigns it. That assignment is the next "why" per [Fix Root Causes](fix-root-causes.md).
- **Remove the asymmetry instead of compensating for it**, per the [Laziness Protocol](laziness-protocol.md). Rotate the role, randomize the assignment, or move the role so no actor holds it on every run. A return path, shared pool, batched hand-off, or periodic rebalance leaves the assignment in place and adds work on every run.

**Stop:**
- Do not start the next fix before the premise is written down and the census exists.
- If the census is even across actors, the premise is not the cause. Look elsewhere and keep the census as evidence.

Distinct from [Redesign from First Principles](redesign-from-first-principles.md), which rebuilds a design around a new requirement. This one questions a fact the current design assumes.
