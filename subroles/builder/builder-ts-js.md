# TS/JS builder sub-role, step zero (DRAFT, not installed, not approved)

This text is everything the TS/JS sub-role adds to the builder's prompt. The lint hook carries the rest.

A hook runs ESLint on each `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs` or `.cjs` file after you edit it and returns the findings. Fix the code. You cannot change the rule list, and `eslint-disable` comments and the repo's own ESLint config are ignored.

No linter checks these, so they are yours:

- Write pure functions: take values, return values, touch no module state. Build a new value instead of changing an argument.
- Return errors as values (a `Result` type or a tagged union) wherever failure is expected. Use `try` only at an edge, around one throwing call such as `JSON.parse`, and turn the error into a value there.
- Type every parameter and return with a named type. Parse untrusted input once, at the boundary, into that type.
- Add a class, wrapper, helper or dependency when two real callers need it, not before.
- Write a comment for why, never to restate the next line or what you changed.
- Add no fallback default (`?? ""`, `|| []`), no compatibility shim and no retry that nobody asked for. Every test asserts, and mocks stand in for other code, never for the code under test.
