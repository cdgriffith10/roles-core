# Fix Root Causes

_Group: Verification. Apply when: debugging._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When debugging, don't fix symptoms. Trace every problem to its root cause and fix it there.

**Why:** Symptom fixes accumulate. Each workaround makes the system harder to reason about, and the real bug remains. Root-cause fixes are slower up front but cut total debugging time.

**Pattern:**
- **Reproduce first** — ideally as a failing unit or Robolectric test using `UiTestHarness`; otherwise exact device steps.
- Ask "why" until you hit the root cause.
- Don't add guards: a `?.`, `?: return`, or `try/catch` that silences a crash is a symptom fix.
- If a workaround needs a paragraph-long comment to justify it, the code is wrong. Fix the code, not the comment.
- Check for the pattern, not just the instance: grep for the same pattern and fix all instances.
- When stuck, instrument. Don't guess: add `Log.d`, read the actual stack trace (`GET /log` on the build box, logcat, test output).

**Restart bugs: suspect state before code.** When something "breaks after restart/update/reinstall", suspect stale persistent state first: the Room DB and its migrations (`BoardGameDatabase.kt`), SharedPreferences (`SettingsManager`), cached images, saved navigation state. If clearing app data restores behavior, the fix is a migration or state validation, not a code tweak elsewhere.
