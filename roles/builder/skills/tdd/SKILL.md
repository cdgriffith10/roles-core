---
name: tdd
description: Test-driven development. Use when the user wants to build features or fix bugs test-first, mentions "red-green-refactor", or wants integration tests.
---

# Test-Driven Development

TDD is the red → green → refactor loop; this is the reference that makes the loop produce tests worth keeping. Apply test-first per `software-design-doctrine` B2 triggers (unclear interface after Design-It-Twice, suspected complexity, unusual behavior, bug isolation, pre-refactor without coverage; legacy on demand). When exploring, read the repo glossary/ADRs (if present) so test names match domain language.

Tests verify behavior through public interfaces, never implementation details: code can change entirely and the tests shouldn't. A good test reads like a specification and survives refactors. Examples: [tests.md](tests.md); mocking: [mocking.md](mocking.md).

**Seams.** A seam is the public boundary you test at. On an approved ticket, the blueprint's tasks are the agreed seams—do not re-ask the user. Outside ticket mode, confirm the public interface and seams with the user before writing tests.

**Anti-patterns:**

- **Implementation-coupled** — mocks internal collaborators, tests private methods, or verifies through a side channel (querying the database instead of the interface). Tell: the test breaks on refactor with behavior unchanged.
- **Tautological** — the assertion recomputes the expected value the way the code does, so it passes by construction. Expected values come from an independent source of truth: a known-good literal, a worked example, the spec.
- **Horizontal slicing** — all tests first, then all implementation. Bulk tests verify imagined behavior and commit to structure before understanding. Work in vertical slices: one test → one implementation → repeat, each test a tracer bullet responding to the last cycle.

**Running tests:** use the repo's AGENTS.md command; on this Mac that is `studio-test` (studio-ci skill). One file per cycle, never the whole suite (see `diagnosing-bugs/references/project-loops.md`).

**Rules of the loop:** Red before green — failing test first, then only enough code to pass it; no speculative features. One seam, one test, one minimal implementation per cycle. Refactor inside the builder's red → green → refactor cycle while tests stay green before committing (`sf-code-review` is read-only and never edits code).
