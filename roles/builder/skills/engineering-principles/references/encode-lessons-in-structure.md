# Encode Lessons in Structure

_Group: Meta. Apply when: you catch yourself writing the same instruction a second time, or see a recurring correction._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Encode recurring fixes in mechanisms (tools, code, metadata, automation) instead of textual instructions. Every error, human correction, and unexpected outcome is a learning signal: capture it, route it, close the loop.

**Why:** Textual instructions need the reader to notice, remember, and comply. Structural mechanisms (compiler errors, lint rules, tests, runtime checks, scripts) enforce the rule without cooperation.

**Pattern:** When you catch yourself writing the same instruction a second time:
1. Ask: can this be a type, a lint/detekt rule, a unit test, a runtime check, or a script?
2. If yes, encode it. Delete the instruction.
3. If no (needs judgment), make the instruction more prominent and add an example of the failure mode.

**Pick the strongest mechanism.** In order: an unrepresentable state that cannot compile (sealed type, value class, non-null type) → a lint rule, test, or banned API that fails `./gradlew :app:testDebugUnitTest` → a canonical helper everyone calls (e.g. `MY_COLLECTION_ID` instead of literal `0`) → a runtime check. Agents copy whatever the surrounding code already does, so a weaker guard becomes the next template.

**Corollary:** If the fix is structural, use only the structural fix. The instruction is the symptom.

**Feedback loop:**
- **Capture every correction.** When the owner corrects you or a test fails, decide: one-off or pattern?
- **Route to the right layer.** One-off → a note in your agent's notes file. Recurring project fix → a test, lint, or `CODEBASE_MAP.md` rule. Recurring workflow fix → a skill change. Systemic → a principle.
- **Close the loop.** Don't just record. Apply it now, or write a concrete todo.

**Anti-patterns:**
- Acknowledging without recording ("I'll keep that in mind" does not survive the session).
- Recording without routing (a note saying a test should exist is wasted until the test exists).
- Fixing without generalizing (fixing one instance, leaving the pattern).
