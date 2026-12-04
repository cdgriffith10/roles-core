# Explain the Number

_Group: Verification. Apply when: before you trust, report, or act on a number you measured: speedup, regression, timing, test count, eval result._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

A measured number is a claim about a system. Before you trust it, report it, or act on it, find what limits it and rule out that it measured something else.

**Why:** A run that went wrong still prints a plausible number. Failed requests, a cache that skipped the work, code that never ran, one side left on default settings, and run-to-run noise all produce results that look fine. If you can't say why the number isn't twice as good, you don't know what you measured.

**Pattern:**
- **Ask "why not double?"** Name the resource or code path that bounds the result: main thread, a Room query on the UI thread, disk, network (BGG's rate limit, the 2s gap in the shelf scanner), recomposition, the emulator itself. Get it from a profile, a trace, or counters taken during a run, then map it to source. A guess from reading code is not a limiter.
- **List what else the number could be measuring and rule each one out with evidence.** Usual suspects: errors, skipped or cached work, an untuned side, noise, a piece too small to matter end to end.
- **Keep the evidence with the number.** Run count, spread (min/max), and the limiter go in the report or a linked file.

**Common traps in this project:**
- "All tests passed" when Gradle reported the task `UP-TO-DATE`/`FROM-CACHE` or ran 0 tests (filter typo). Check the test count in `app/build/test-results/` or rerun with `--rerun-tasks`.
- A timing from a debug build on the emulator, compared against a different device or build.
- A screenshot "unchanged" because verification was off (`roborazzi.test.verify=false`).

**Mini checklist for a performance claim:** same build type and device both sides; warm-up run discarded; ≥5 runs; report median and spread; name the limiter; confirm both sides did the same work (same rows, same network responses).

You skipped this when a number has no run count, no spread, or no named limiter, or when the time saved is larger than the time the changed piece took in the first place.

Distinct from [Prove It Works](prove-it-works.md), which checks an output is real. This checks that a measured number means what you say it means.
