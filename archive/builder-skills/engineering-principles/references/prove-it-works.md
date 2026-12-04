# Prove It Works

_Group: Verification. Apply when: after a task, before declaring it done._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Verify every task output by checking the real thing directly. Don't infer from proxies, self-reports, or "it compiles".

**Why:** Unverified work has unknown correctness. Indirect checks (file timestamps, a sub-agent saying "done", an old screenshot, a green compile) feel cheaper than direct observation, but acting on a wrong inference costs far more than checking.

**Check the real thing, not a proxy:**
- "It compiles" (`./gradlew :app:compileDebugKotlin`) is not proof of behavior. Run `./gradlew :app:testDebugUnitTest` and confirm the relevant tests actually ran (not `UP-TO-DATE`, non-zero count) — see [Explain the Number](explain-the-number.md).
- For UI: a Robolectric test that drives the screen on `UiTestHarness` and asserts what's on screen; for visual changes, open the Roborazzi PNG/diff and look at it.
- For DB changes: read the actual row back (a DAO test on in-memory Room), and for migrations, run the app on a device with old data.
- For device-only behavior (camera, BGG/Gemini network, migrations on real data): push, then run it on the real device or emulator your project uses and keep the log.
- A sub-agent's "all done" is a claim. Re-run its check yourself.
- When verification fails, suspect the observation method (stale build, wrong device, cached golden, wrong branch) before suspecting the system.

## Script the check when you can
The strongest proof is a deterministic script or test that reruns the same comparison, not a one-time eyeball. Write it, run it, and keep its output as evidence a reviewer can rerun instead of trusting your word.

Show the evidence to the owner in the report (command + key output lines). Commit the check only when the work is big enough that the trail must be auditable later (a large port or migration); otherwise keep it local. The verification-auditor skill applies this against a blueprint.
