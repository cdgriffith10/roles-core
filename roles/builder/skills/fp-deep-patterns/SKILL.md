---
name: fp-deep-patterns
description: On-demand reference for deep functional programming patterns (parametricity, monoids, combinator algebras, property-based testing laws, pull transducers). Load ONLY when a ticket designs a reusable library, combinator algebra, streaming pipeline, or algorithmic core — never as a default builder block and never as a child sub-role.
---

# Deep Functional Programming Patterns (On-Demand Skill)

Load this skill only when the ticket builds a reusable core algorithm, combinator library, parser, or streaming pipeline. Per Q115 and `LAYER-STUDY.md` Stage 0b (97.2% of Drake's Python changes are boundary + tests, 2.5% logic, 0.2% data), this material stays out of the default builder prompt and is **not** a child sub-role of `builder`.

## 1. Parametricity & Higher-Order Generalization
- **Follow the types (parametricity):** A generic function `f<A>(...)` knows nothing about `A` except the operations passed as arguments or trait bounds. Never inspect runtime types (`isinstance`, `typeof`, `Any::downcast_ref`, `type_name`) inside a generic helper.
- **2-caller discipline:** Start with concrete types. Extract a generic parameter, trait, or higher-order combinator only when **two real callers** need it — never generalize speculatively for one caller.
- **Minimize primitives, derive combinators:** Keep the primitive set small and orthogonal so tricky invariants (timeouts, backtracking commit flags, state threading) live in one place. Oscillate between algebra and representation: promote an operation to a primitive only when derived composition cannot preserve allocation or stack bounds (e.g., `slice` avoiding intermediate lists, iterative `many` avoiding stack overflow).

## 2. Monoids, Single-Pass Fusion & Weakest-Sufficient Composition
- **Associative summaries (monoids):** When partial results combine across chunks or parallel workers, define an associative `combine(a, b)` with an explicit `empty` identity (e.g., chunked `Stub`/`Part` summaries rather than naive counters or quadratic left-concatenation).
- **Single-pass traversal fusion:** Combine multiple reductions over a stream or large collection (e.g., sum + count, min + max) into one product accumulator so input is traversed once.
- **Weakest-sufficient sequencing:** Keep independent steps structurally independent (parallel fan-out, accumulating validation errors across all fields). Use dependent sequential chaining (`flatMap`, sequential `await`) only when step `N + 1` genuinely requires step `N`'s result.

## 3. Pull Transducers & Scoped Local Mutation
- **Pure pull transducers:** Separate incremental stream transforms `step(state, item) -> (output, next_state)` from the handle-owning edge. Never return a bare lazy generator/iterator that holds an open file or socket handle across consumer early exit (`take`, `break`, error).
- **Local unobservable mutation:** In-place mutation (e.g., local buffer or array sort) preserves referential transparency only when the mutable object is allocated locally and neither a reference nor a backing view escapes the function.

## 4. Algebraic Laws & Property-Based Testing
- **Laws to test when they apply:** Round-trip (`decode(encode(x)) == x`), idempotence (`sort(sort(x)) == sort(x)`), associativity (`combine(combine(a, b), c) == combine(a, combine(b, c))`), identity (`combine(empty, x) == x`), functor structure preservation (`map(x, id) == x`), and order determinism.
- **`Proved` vs. `Passed`:** Exhaustively check small finite domains (`bool`, small enums) and run deterministic 1-shot checks once instead of 100 random iterations.
- **Preconditions & shrinking:** Encode explicit generator preconditions (`non_empty_list` rather than discarding empty cases late) and minimize failing inputs. Test concurrency combinators under bounded pools (including a 1-worker pool) to expose blocking deadlocks.

## 5. Anti-Over-Abstraction Guardrails (Rust / Python / TS-JS)
- Do **not** emulate higher-kinded types (`Functor`, `Applicative`, `Monad`, `Free`, `OptionT`/`StateT`) in Rust, Python, or TypeScript.
- Do **not** translate Scala `@tailrec` loops into unbounded recursion in Rust, Python, or JS/TS (none guarantees tail-call elimination); use iterator chains, comprehensions, or local loops.
- Do **not** copy Scala multi-argument-list currying (`f(xs)(g)`) or singly linked `Cons`/`Nil` lists as default sequences.
