# Exhaust the Design Space

_Group: Core. Apply when: a novel UI interaction or architectural decision with no precedent in the codebase._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When a novel interaction or architectural decision has no precedent, explore several concrete alternatives before implementing. Building the wrong thing costs more than exploring three options.

**The rule:** When the right answer is not obvious, build 2-3 competing prototypes or sketches, compare them side by side, then commit. "Design it twice" is this rule by another name. A second flavor of the first shape does not count — the options must differ in kind.

**How here:**
- UI: sketch each option as a throwaway Composable with `@Preview` or a Roborazzi capture on the `UiTestHarness` fixture, and compare the PNGs side by side.
- Architecture: write each option as a short sketch (types + one call site). For bigger forks, spawn 2-3 isolated sub-agents (the Agent tool, fresh context), each told to pursue one named approach, then compare their results.
- Show the owner the options in plain words with the trade-off of each, and your pick.

**When it applies:** novel UI interactions (no prior art in the app); architecture choices with several viable approaches; product decisions where the experience depends on feel, not logic.

**When it doesn't:** mechanical work with an established pattern; bug fixes or refactors with a clear target; changes where constraints leave only one viable approach.
