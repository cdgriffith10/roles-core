# Separate Before Serializing Shared State

_Group: Architecture. Apply when: concurrent actors (coroutines, sub-agents, scripts) might write the same file, branch, key, or object._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When concurrent actors might share mutable state, first ask whether they need the same mutable object. If not, remove the sharing. When sharing is real, enforce serialization structurally (single writer, sequential phases, atomic update, lock). Instructions and conventions are not concurrency control.

**Why:** Concurrent writes create race conditions that are intermittent, hard to reproduce, and expensive to debug.

**Pattern:**
1. **Identify shared mutable state:** files two sub-agents both edit, a branch two workers push to, a `MutableStateFlow` or `var` list several coroutines modify, one SharedPreferences key written from two places.
2. **Default: eliminate the shared write target.** Do these actors need one canonical object, or are they publishing independent facts? Give each its own owned file, key, branch, or state holder, and merge only where it's read. Two sub-agents editing `BoardGameViewModel.kt` at once is shared mutation; give them disjoint files (or have one own the shared file) and merge afterwards. Two coroutines each writing their own field into one state object is still shared mutation; separate `StateFlow`s combined at read time are not.
3. **Only when one shared target is a real invariant, serialize structurally:** `MutableStateFlow.update { }` (atomic compare-and-set), a `Mutex`, a single-writer actor/channel, Room `@Transaction`, or sequential phases for sub-agents. Treat "we need a lock" as a design smell to check, not the default answer.
