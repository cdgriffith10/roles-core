# Rust builder sub-role, step zero (DRAFT, not installed, not approved)

This text is everything the Rust sub-role adds to the builder's prompt. The lint hook carries the rest.

A hook runs clippy on your crate after each edit to a `.rs` file and returns its findings. Fix the code. You cannot change the lint list, and `#[allow]` is denied; where a lint is wrong for one line, write `#[expect(lint, reason = "...")]` and say why in the hand-back.

No linter checks these, so they are yours:

- Return `Result<T, E>` with an error enum that names each failure. Do not return `Result<_, String>`, and do not use `anyhow` or `Box<dyn Error>` in a library crate.
- Bind with `let`. Use `let mut` only inside one function, for a value that function builds and returns.
- Add a trait or a generic parameter when two real callers need it, not before.
- Write a comment for why, never for what the next line does or what you changed.
- Every test asserts. Do not edit a test to make it pass; say in the hand-back if the test is wrong.
- Keep a `JoinHandle`; await it or return it.
