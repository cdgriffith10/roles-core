# Migrate Callers Then Delete Legacy APIs

_Group: Architecture. Apply when: introducing a new internal API while old callers still exist._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When a new API is the right design, migrate the callers and remove the old API in the same refactor wave. Don't keep compatibility layers.

**Rule:**
- Don't keep a legacy path only because internal callers still exist.
- Inventory callers (`grep -rn` / IDE usages), migrate them, delete the old API immediately.
- Temporary adapters (`@Deprecated(replaceWith = ReplaceWith(...))`, wrapper functions) are exceptional and time-boxed, not default architecture.
- Update tests to assert the new contract; delete tests that only protect pre-refactor implementation details.

**When it applies:**
- No external users depend on backward compatibility (true for this app's internal Kotlin code; **not** true for the Room schema on users' phones — persisted data still needs a migration).
- The project can absorb a coordinated breaking change.
- The new API is part of a simplification or refactor.

Keeping both old and new APIs creates two-path complexity, slows cleanup, and makes the codebase feel append-only.
