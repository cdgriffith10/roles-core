---
name: tdd
description: Test-driven development. Use when the user wants to build features or fix bugs test-first, mentions "red-green-refactor", or wants integration tests.
---

# Test-Driven Development

TDD is the red → green loop; this is the reference that makes the loop produce tests worth keeping. When exploring, read `CONTEXT.md` (if present) so test names match the domain language, and respect ADRs in the touched area.

Tests verify behavior through public interfaces, never implementation details: code can change entirely and the tests shouldn't. A good test reads like a specification and survives refactors. Examples: [tests.md](tests.md); mocking: [mocking.md](mocking.md).

**Seams.** A seam is the public boundary you test at. Tests live only at seams that are written down and confirmed with the user BEFORE any test is written — no test at an unconfirmed seam. Ask: "What's the public interface, and which seams should we test?" Agreeing seams up front puts effort on critical paths, not every edge case.

**Anti-patterns:**

- **Implementation-coupled** — mocks internal collaborators, tests private methods, or verifies through a side channel (querying the database instead of the interface). Tell: the test breaks on refactor with behavior unchanged.
- **Tautological** — the assertion recomputes the expected value the way the code does, so it passes by construction. Expected values come from an independent source of truth: a known-good literal, a worked example, the spec.
- **Horizontal slicing** — all tests first, then all implementation. Bulk tests verify imagined behavior and commit to structure before understanding. Work in vertical slices: one test → one implementation → repeat, each test a tracer bullet responding to the last cycle.

**Running tests:** use the repo's AGENTS.md command; on this Mac that is `studio-test` (studio-ci skill). One file per cycle, never the whole suite (see `diagnosing-bugs/references/project-loops.md`).

**Rules of the loop:** Red before green — failing test first, then only enough code to pass it; no speculative features. One seam, one test, one minimal implementation per cycle. Refactoring is not part of the loop — it belongs to the review stage (`sf-code-review`), not the red → green cycle.
