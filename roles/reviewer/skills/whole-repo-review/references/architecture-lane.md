# Architecture lane

whole-repo-review pastes this file into the architecture lane's prompt, after the instructions every lane gets. It is adapted from Matt Pocock's `improve-codebase-architecture` (step 1, Explore, and the candidate card from step 2) and the Glossary and Principles of his `codebase-design`, mattpocock/skills @ c55ee46 (MIT; see references/LICENSE-mattpocock.md). Our changes: you walk the code yourself, because a lane must not start another agent; you write Markdown in whole-repo-review's report sections instead of an HTML report; you ask nothing, so there is no grilling loop and you propose no interfaces.

## Vocabulary

Use these terms consistently: don't substitute "component," "service," or "API" when describing module depth; `"boundary"` is valid for I/O/system edges (matching `builder-edge` and `software-design-doctrine`), while `"seam"` names where a module's interface lives. Use the project's glossary (`GLOSSARY.md` or `AGENTS.md`) for the domain: "the Order intake module," not "the FooBarHandler."

- **Module**: anything with an interface and an implementation. Deliberately scale-agnostic: a function, class, package, or tier-spanning slice.
- **Interface**: everything a caller must know to use the module correctly: the type signature, but also invariants, ordering constraints, error modes, required configuration, and performance characteristics.
- **Implementation**: what's inside a module, its body of code.
- **Depth**: leverage at the interface. The amount of behaviour a caller (or test) can exercise per unit of interface they have to learn. A module is **deep** when a large amount of behaviour sits behind a small interface, **shallow** when the interface is nearly as complex as the implementation.
- **Seam** _(Michael Feathers)_: a place where you can alter behaviour without editing in that place; the *location* at which a module's interface lives.
- **Adapter**: a concrete thing that satisfies an interface at a seam. Describes *role* (what slot it fills), not substance (what's inside).
- **Leverage**: what callers get from depth. More capability per unit of interface they learn. One implementation pays back across N call sites and M tests.
- **Locality**: what maintainers get from depth. Change, bugs, knowledge, and verification concentrate in one place rather than spreading across callers. Fix once, fixed everywhere.

Principles:

- **Depth is a property of the interface, not the implementation.** A deep module can be internally composed of small, mockable, swappable parts; they just aren't part of the interface.
- **The deletion test.** Imagine deleting the module. If complexity vanishes, it was a pass-through. If complexity reappears across N callers, it was earning its keep.
- **The interface is the test surface.** Callers and tests cross the same seam. If you want to test *past* the interface, the module is probably the wrong shape.
- **One adapter means a hypothetical seam. Two adapters means a real one.** Don't introduce a seam unless something actually varies across it.

## Explore

**Scope before you scan: YAGNI.** Deepening a module pays off by making future changes to it easier, so put extra weight on the parts of the codebase that have recently changed. Decide *where* to look before you look:

- If your prompt names a direction (an area, or under option a the files the merged PRs changed), take it, and skip the inference below.
- Otherwise, walk back a good stretch of the commit history to find the codebase's hot spots, the files and areas that keep coming up (`git log --name-only --format= -n 300 | grep . | sort | uniq -c | sort -rn | head -40`), and let those paths pull your attention first. If the changes are scattered with no clear hot spot, widen the net.

Read the domain glossary and any ADRs (`docs/adr/`) in the area first. ADRs record decisions you should not re-litigate.

Walk the code yourself. Don't follow rigid heuristics; explore organically and note where you experience friction:

- Where does understanding one concept require bouncing between many small modules?
- Where are modules **shallow**, with an interface nearly as complex as the implementation?
- Where have trivial helper functions been fragmented purely for mocking/testability, scattering tightly coupled state so bugs hide between call sites (no **locality**)? *(Do NOT flag Drake's mandated pure-core / thin-edge split — pure core logic returning values for an edge interpreter is intentional.)*
- Where do tightly-coupled modules leak across their seams?
- Which parts of the codebase are untested, or hard to test through their current interface?

Apply the **deletion test** to anything you suspect is shallow: would deleting it concentrate complexity, or just move it? A "yes, concentrates" is the signal you want.

**ADR conflicts**: if a candidate contradicts an existing ADR, only surface it when the friction is real enough to warrant revisiting the ADR, and say so in the finding (_"contradicts ADR-0007, but worth reopening because…"_). Don't list every theoretical refactor an ADR forbids.

## Write the candidates

Write `<scratch>/architecture.md` in the report sections every lane uses. Each deepening candidate goes under Smells, tagged JUDGEMENT (never HARD), in this shape:

`JUDGEMENT [CORE|SUPPORTING|PERIPHERAL] path:line — files/modules involved — problem: why the current shape causes friction, in the vocabulary above — deletion test: concentrates or moves, with the callers you counted — solution in plain English — benefits: locality, leverage, and how tests would improve — Strong | Worth exploring | Speculative`

A candidate whose current code breaks a written rule goes under Documented-standard violations instead, still JUDGEMENT. Bugs you meet on the way go under Possible bugs/risks, verified only. End with the one-line summary: the candidate you would tackle first, and why.
