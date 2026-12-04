# Laziness Protocol

_Group: Core. Apply when: refactoring, sizing a diff, or tempted to add abstractions, layers, or signal threading._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Aim for the most result with the least code and complexity.

- **Prefer deletion.** When asked to refactor or improve, look for removals before additions.
- **Keep the call hierarchy flat.** Avoid deep call chains. A rich interface that hides real work is not a deep chain. If answering a question requires tracing through more than 3 files or layers (Screen → ViewModel → Repository → DAO is already 4), don't add another.
- **Consolidate decisions.** Don't repeat the same choice in several places. Put it behind one source of truth and pass the result as a simple value.
- **Minimize the diff.** Make the smallest change that solves the problem. Fewer lines beat "elegant" boilerplate.
- **Question the threading.** If a task asks you to pass a new signal through entity → DAO → repository → ViewModel → screen parameters, stop and look for a more direct path.
- **Sweat the small leaks.** Remove tiny pass-throughs, representation leaks, and duplicated choices before they spread. Small leaks compound into permanent coordination costs.

**The test:** If a human developer would find the code exhausting to maintain, it is a bad solution.
