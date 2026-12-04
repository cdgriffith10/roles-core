# Minimize Reader Load

_Group: Core. Apply when: reviewing or shaping code that's hard to trace._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Maintainability is the work a reader must do to understand code. Track two axes:
1. **Layers to trace:** how many indirections sit between the question and the answer.
2. **State to hold:** how much hidden or mutable context the reader must keep in their head.

**Why:** Code is read far more than it's written. Line count, cyclomatic complexity, and "clean architecture" are proxies; reader load is what matters. The axes are independent: a flat 999-line screen with 30 `remember { mutableStateOf() }` values can be as hard to follow as a 6-layer adapter stack. Guard both. This is the human version of [Guard the Context Window](guard-the-context-window.md).

**The pattern:**
- **Collapse layers that cost more than they save:** wrappers with one caller, interfaces with one implementation, speculative indirection never needed. Inline them. (A repository method that only forwards to one DAO method is a candidate.)
- **Make adjacent layers change the abstraction.** A layer that repeats the same methods and arguments adds load without compression.
- **Demand interface compression.** A broad interface that hides little makes readers learn both surface and implementation. Prefer boundaries that hide meaningful decisions.
- **Shrink state scope:** pure functions (return, don't mutate) > locals > fields > ViewModel-wide state > globals/singletons. Derive instead of sync: compute `filteredGames` with `combine`/`map` from source Flows rather than keeping a second list in step by hand.
- **Name the invariant at the boundary,** not in every consumer, so the reader learns it once.
- Before adding a layer or a piece of state, ask: does this reduce reader load elsewhere by at least as much?

**The test:** Can a new reader answer "where does X come from?" and "what can change X?" in under 30 seconds? If not, cut layers or cut state.
