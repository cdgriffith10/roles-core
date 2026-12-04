# Redesign from First Principles

_Group: Core. Apply when: integrating a new requirement into an existing design._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

When integrating a change, don't bolt it onto the existing design. Redesign as if the requirement had been there from the start.

- Read all affected files and understand the current design (start from `CODEBASE_MAP.md`).
- Ask: "If we were writing this from scratch with this requirement, what would we build?"
- Propagate the change through every reference: domain types, pure core functions, edge adapters/schemas, tests, goldens, `CODEBASE_MAP.md`, docs and comments.
- Think about the whole redesign, then deliver it in increments ([Sequence Work into Verifiable Units](sequence-verifiable-units.md)).

This is how you keep option value when changing an existing design. Distinct from [Attack the Premise](attack-the-premise.md), which questions a fact the current design assumes after fixes keep failing.
