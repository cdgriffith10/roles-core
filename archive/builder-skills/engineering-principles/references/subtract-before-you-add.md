# Subtract Before You Add

_Group: Core. Apply when: sequencing an addition, refactor, or rewrite._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When evolving a system, remove complexity first, then build.

**Why:** Adding to a complex system compounds complexity. Removing first leaves less code, reveals the essential structure, and usually makes the next design obvious. Default to subtraction.

Make simplification a continual investment: leave the design slightly simpler and more capable, behind the same or smaller surface, than you found it.

**The pattern:**
- Sequence removal before construction (delete dead code, unused composables, unused DAO queries, stale prefs first — in its own commit).
- Cut before you polish: get to the minimum before investing in quality.
- Design for observed usage, not speculative edge cases.
- No speculative validators, parsers, or guards beyond what the spec demands (boundary parsing of untrusted external input once at the edge is required, not speculative; defensive re-checks inside the pure core are speculative).
- Simplify instructions and prompts (e.g. the Gemini prompts): remove redundant instructions and excess templates.
- When a reference or doc has no novel content, delete it rather than leaving a stub.
