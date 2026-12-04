# Model the Domain

_Group: Architecture. Apply when: writing stateful logic, or code that branches a lot or repeats a shape assumption across files. Also: any new code — name the data shape first._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Encode the real domain in a data structure instead of scattering it across conditionals.

**Why:** Scattered booleans, repeated shape assumptions, and branching spread across files are accidental complexity. A structure that matches the domain makes invalid states unrepresentable and deletes branches. Choosing it while writing is cheap; recovering it later looks like a refactor and gets deferred.

**Reach for structures like these:**
- A state machine / sealed UI state instead of scattered booleans:
```kotlin
sealed interface ScanState {
    data object PickPhoto : ScanState
    data class Reviewing(val names: List<String>) : ScanState
    data class Fetching(val done: Int, val total: Int) : ScanState
    data class Failed(val message: String) : ScanState
}
// instead of isLoading, isReviewing, error: String?, progress: Int?
```
- A typed model (data class) instead of loose parameters or repeated shape assumptions.
- A map, registry, lookup table, `enum class` with properties, or sealed hierarchy (like `Screen` in `Navigation.kt`) instead of `when`/`if` chains spread across files.
- A reducer or event model (`fun reduce(state, event): State`) instead of ad hoc state mutations in the ViewModel.
- A module organized around one body of domain knowledge (campaigns, groups) instead of a sequence like load → validate → transform → save. Execution order is not ownership.
- A small module boundary that gathers repeated behavior, ownership, or invariants.
- A queue, cache, index, graph/tree, or normalized table where the access pattern calls for it (Room relations and cross-ref tables are this).
- Anything else that fits. When nothing fits, work out what the code must never allow and how the data is read, then find the structure that encodes exactly that.

Don't force an abstraction. Prefer boring code if the current shape is clear, local, and unlikely to grow. Be skeptical of an abstraction that adds indirection without removing branches, duplicated rules, invalid states, or lifecycle risk.

**Signs you skipped this:** a new feature grows an existing if/else or `when` chain by one more branch; a second boolean that must stay in sync with the first; phase-named modules that repeat the same domain rules across steps.
