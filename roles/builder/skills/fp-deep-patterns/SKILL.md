---
name: fp-deep-patterns
description: On-demand reference for `builder-core` when designing a reusable library, combinator algebra, parser, or streaming pipeline. Never loaded by default and never a child sub-role.
disable-model-invocation: true
---

# Deep Functional Programming Patterns (On-Demand — `builder-core`)

Load only when a ticket designs a reusable combinator algebra, parser, or streaming library. Root purity, 2-caller discipline, ADTs, monoids, and basic law testing already live in `builder.md` and Set B+ sub-roles; this file holds only the deeper combinator-library mechanics.

## 1. Algebraic API Design (Primitives vs. Derived Combinators)
- **Design algebra and laws before representation:** Let operations and equational laws define a type's meaning first; derive higher-level combinators (`map2`, `sequence`, `traverse`, `many1`) from a minimal orthogonal primitive core so tricky invariants (timeouts, commit flags, state threading) live in one place.
- **Oscillate between algebra and representation:** Promote an operation to a primitive only when derived composition cannot preserve allocation or stack bounds (e.g., `slice` avoiding intermediate list allocations in a parser, iterative `many` avoiding stack overflow).
- **Explicit non-strictness & commit boundaries:** Recursive combinators diverge unless the second operand of `product`/`or` is non-strict. For fallback chains (`or`), make backtracking commitment (`attempt`) and structured error stacks (`scope` push vs. `label` replace) explicit—format strings only at the human boundary.

## 2. Pull Transducer & Streaming Mechanics
- Separate pure incremental transforms (`step(state, item) -> Emit | Await | Halt`) from handle-owning brackets (`acquire/use/release`), ensuring downstream early halt propagates cleanup upstream (`Kill`) without leaking handles or memoizing the whole stream.

## 3. Anti-Scala-Port Guardrails (Rust / Python / TS-JS)
- Do **not** emulate higher-kinded typeclasses (`Functor`, `Applicative`, `Monad`, `Free`, `OptionT`/`StateT`) in Rust, Python, or TypeScript.
- Do **not** translate Scala `@tailrec` loops into unbounded recursion (none of Rust/Python/V8 guarantees TCO), multi-argument-list currying (`f(xs)(g)`), or singly linked `Cons`/`Nil` lists as default sequences.
