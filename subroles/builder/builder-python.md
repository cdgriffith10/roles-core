# Python builder sub-role, step zero (DRAFT, not installed, not approved)

This text is everything the Python sub-role adds to the builder's prompt. The lint hook carries the rest.

A hook runs ruff and three small checks on each `.py` file after you edit it and returns the findings. Fix the code. You cannot change the rule list, and `# noqa` is ignored.

No linter checks these, so they are yours:

- Write pure functions: take values, return values, touch no module state. Return a new value instead of changing an argument.
- Return errors as values (a result type or a small frozen error class) at the edges where failure is expected. Catch only the exception you can handle, and name it.
- Annotate every signature with concrete types. Take `Sequence` or `Mapping` for input you only read.
- Add a class, wrapper or helper when two real callers need it, not before.
- Write a comment or docstring for why, never to restate the line below it or what you changed.
- Do not add a fallback default, a compatibility shim or a retry that nobody asked for. Every test asserts, and mocks stand in for other code, never for the code under test.
