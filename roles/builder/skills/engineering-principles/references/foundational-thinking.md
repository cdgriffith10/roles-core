# Foundational Thinking

_Group: Core. Apply when: before writing logic: choosing core types and data structures, sequencing scaffold vs feature, deciding what concurrent code shares._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

**Structural decisions** protect option value. **Code-level decisions** protect simplicity.

**Data structures first.** Get the data shape right before writing logic. Define core types early (Room entities, UI state classes, sealed routes), trace every access pattern (which DAO queries, which screens read it), and choose structures that match the dominant paths.

At code level, DRY the structure, not every line. Types and data models should converge. Three similar statements still beat a premature abstraction. Prefer explicit over clever. Test behavior and edge cases, not line counts.

**Concurrency corollary.** Before sharing state between actors (coroutines, Flows, sub-agents editing files), ask "what happens if another actor modifies this concurrently?" If the answer isn't "nothing", isolate. See [Separate Before Serializing Shared State](separate-before-serializing-shared-state.md).

**Scaffold first.** If something helps every later phase, do it first. Ask "does every later phase benefit from this existing?" Test harness (`UiTestHarness`), fixtures, shared types, a migration, CI checks are scaffold. Sequence for option value: setup before features, tests before fixes. Keep commits small and single-purpose.

Each increment should land a coherent abstraction or deepen one that exists. Don't spread a new capability across callers as special-case coordination.

Subtraction comes before scaffolding. Remove dead code first, then lay foundations ([Subtract Before You Add](subtract-before-you-add.md)).
