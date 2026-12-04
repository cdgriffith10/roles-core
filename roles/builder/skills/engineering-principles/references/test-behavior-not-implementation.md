# Test Behavior, Not Implementation

_Group: Verification. Apply when: writing, changing, reviewing, or keeping a test._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

A test calls the code the way its users do and asserts what they observe against a literal expected value. A test that asserts which calls the code made, or restates a constant the code contains, does neither.

**The check:** before you keep a test, ask: would it still pass if every function it calls returned `null`, `Unit`, an empty list, or a default? If yes, it observes no behavior and cannot fail for a defect. Rewrite the assertion or delete the test.

**Why:** A test that can't fail for a defect costs build time and review attention and catches nothing. A constant pin also fails when someone legitimately edits the constant, so it blocks good edits.

**Five shapes that still pass when the code does nothing (JUnit / Kotlin):**
- **Weak or no assertion:** no assert, or only `assertNotNull`, `assertTrue(x is Foo)`, `assertTrue(list.size > 0)`, "doesn't throw".
- **Mock or absence only:** only `verify { repo.insert(any()) }` / `verify(exactly = 0)`, `assertNull`, `assertTrue(list.isEmpty())`, `assertNotEquals(wrong, x)`; in Compose tests, only `assertDoesNotExist()`.
- **Self-referential:** expected value comes from the code under test: `assertEquals(f(a), f(a))`, `assertEquals(buildUrl(id), parsed.url)`.
- **Constant pin:** restates a hand-maintained constant, default, table row, or prompt: `assertEquals(0, MY_COLLECTION_ID)`, `assertTrue(PROMPT.contains("You are"))`.
- **Fixture asserts fixture:** asserts data the test built or a value set up in `@Before`, and the subject never runs in the test body.

**The fix:** call the subject in the test body with one concrete input and assert the literal output or observable effect:
```kotlin
assertEquals(listOf("Azul", "Catan"), gamesFor(players = 2, games = fixture).map { it.name })
// Compose (UiTestHarness):
composeRule.onNodeWithText("Log play").performClick()
composeRule.onNodeWithText("Catan").assertIsDisplayed()
```
- For an absence, assert the presence on the other input in the same test.
- For a constant, test the mechanism that reads it with one input instead of restating the value.
- For a mock, assert the payload it received or the state after the call (prefer the real in-memory Room DB from `UiTestHarness` over mocks).
- When no such assertion exists, delete the test.

**Keep:** tests of a relation across tables (a foreign key target exists, a key present in two tables), Roborazzi golden screenshots (they compare real rendered output), and compile-time checks.
