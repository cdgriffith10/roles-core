# Build the Lever

_Group: Core. Apply when: any non-trivial work: edits, migrations, analyses, checks._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When the work isn't trivial, build the tool that does it (or proves it) instead of doing it by hand.

**Why:** Two payoffs. Throughput: a script, codemod, or generator does the work the same way every time and reruns for free. Confidence: the tool is one artifact a reviewer can read and rerun. Hand-done changes can only be re-verified by redoing them. A deterministic script turns "trust me" into "run this".

**Pattern:** Default to building the lever. Skip it only when the task is trivial — a couple of obvious edits you can see at a glance.
- Do the first unit by hand to learn the recipe, then build the tool. Prove it by rerunning it on that unit and diffing against your hand-done version. Make it safe to rerun.
- Examples here: a `sed`/`perl`/Kotlin-script codemod for renaming across `ui/*`; a generator for repetitive screen or test boilerplate; a script that dumps the Room DB (`sqlite3` on an exported `.db`) and queries it for analysis; a unit test or shell check that verifies the claim.
- A deterministic lever beats fan-out. If the tool can process every unit in one pass, run it yourself. Don't spawn sub-agents to hand-apply what a script can do.
- When you do fan work out with the Agent tool, write the lever as one brief file all sub-agents read: the recipe, the verification command, and the do-not-touch fences. Keep it outside the sub-agents' write scope so they can't quietly edit the contract.
- Applying this principle produces a file. If you cite it and there is no script, codemod, generator, test, or sub-agent brief in the diff or report, you didn't apply it.
- Commit the lever (e.g. under `scripts/`) when the work outlives the session.

**Balance:** The bar is triviality, not repetition. A one-off still earns a lever when the lever is what makes the work checkable. Per the [Laziness Protocol](laziness-protocol.md), build the smallest script that does or proves the job, never a framework.

Distinct from [Encode Lessons in Structure](encode-lessons-in-structure.md), which turns a recurring instruction into a durable guardrail. This is throughput and reviewability on the work in front of you. For scripting the verification itself, see [Prove It Works](prove-it-works.md).
