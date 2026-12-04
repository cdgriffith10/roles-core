# Outcome-Oriented Execution

_Group: Core. Apply when: planned rewrites and migrations with explicit phase boundaries._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Optimize for the intended, verifiable end state rather than keeping every intermediate state smooth.

**Why:** Keeping every intermediate step fully stable often creates temporary compatibility code that becomes long-lived debt. Converge on the target design and prove correctness at explicit verification points.

**Core rule:**
- End-state integrity beats transitional stability.
- Intermediate breakage is acceptable only in Drake-approved multi-ticket planned migrations with explicit phase boundaries (e.g. on a migration branch) — never in single-ticket builder runs, where each task leaves the app compiling and tests green.

**Guardrails:**
- Scope this strictly to Drake-approved multi-ticket migrations with explicit phases (single-ticket runs follow `blueprint-architect` + `ticket`: compiling & green per task).
- Declare up front where temporary breakage is acceptable ("tests in `ui/campaigns` will fail until phase 3").
- Keep high-signal checks running on the areas you're actively touching (`./gradlew :app:compileDebugKotlin` at minimum).
- Require full verification at the end: `./gradlew :app:compileDebugKotlin`, `./gradlew :app:testDebugUnitTest` green, goldens reviewed, and a real-device run via the build webhook when DB migrations, camera, or network are involved.
- Never ship (push to main) an intermediate broken state. Users' persisted data is never "temporarily broken".

Pairs with [Sequence Work into Verifiable Units](sequence-verifiable-units.md): this decides *where* breakage is allowed; that one keeps each unit checkable.
