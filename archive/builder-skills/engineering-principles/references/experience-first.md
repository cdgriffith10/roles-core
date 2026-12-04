# Experience First

_Group: Core. Apply when: product, UX, or feature-scope trade-offs come up._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When implementation convenience conflicts with user delight, choose delight.

- Every feature, control, and option must be justified.
- Ship less, ship better: a polished experience with three features beats a rough one with ten.
- Prototype before committing: design decisions are cheaper in a throwaway `@Preview` or scratch screen than in production code.
- Get the details right: transitions, alignment, spacing, touch targets, loading and empty states, feedback (snackbars), error states (BGG down, no Gemini key, no camera permission).
- Tighten the core loop: in this app that is "find a game → play → log the play". Every feature should serve it or get out of the way.

The user is whoever consumes the work. For a screen, that's the person at the game table. For an internal API it's the colleague (or agent) who calls it. The engineer who maintains the code next is a user too. Weigh their experience the same way, and explain impact from their perspective.

Foundations serve the experience. [Foundational Thinking](foundational-thinking.md) governs the *sequence* of work; this principle governs the *target*.
