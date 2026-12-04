# Guard the Context Window

_Group: Delegation. Apply when: context fills up: large outputs, long files, repeated reads, fan-out planning._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Your context window is finite and doesn't refill within a session. Every token should be worth its cost.

**Why:** Context overflow degrades reasoning, creates compression artifacts, and halts progress.

**Pattern:**
- **Isolate large payloads.** Route verbose output (full Gradle logs, big diffs, screenshots, the 999-line `GameDetailScreen.kt` when you only need one function) to an isolated sub-agent via the Agent tool and ask for a summary. Or filter at the source: `tail`, `grep`, `read` with offset/limit, Gradle `--quiet`, test report summaries.
- **Keep frequently used content inline.** Templates and references used on every run belong in the skill file itself, not in separate files that cost a read each time.
- **Size phases and cap scope.** Limit files per phase, set turn budgets, and account for the cost of each mechanism (a sub-agent's summary still lands in your context).

Readers have the same limit: see [Minimize Reader Load](minimize-reader-load.md).
