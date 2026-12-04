# Type System Discipline

_Group: Architecture. Apply when: designing types, reviewing a function signature, or writing Kotlin._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

The Kotlin compiler is a proof assistant. Use it to eliminate impossible states, mixed-up primitives, and unhandled variants at compile time. A case the types let you ignore becomes a runtime crash the compiler could have stopped. Prefer defining errors and special cases out of existence over adding handlers.

**The patterns:**
- **Make illegal states unrepresentable.** Model variants as `sealed interface`/`sealed class` (or `enum class` with properties). Don't model state as a bag of nullable fields where contradictory combinations compile. Anti-pattern: `data class Campaign(val completed: Boolean, val completedAt: Long?)` admits `completed = true, completedAt = null`. Derive the boolean (`val completed get() = completedAt != null`) or model `sealed interface Status { data object Open; data class Done(val at: Long) }`. If a bug makes you ask "wait, can this combination happen?", the type is too loose. (Room entities are flat columns; map them to a sealed domain type at the repository boundary if needed.)
- **Types are constructions, not restrictions.** Build the type from the values you want instead of carving them out with checks. A non-empty list is `head + rest`, not a list with a size check. A valid time range is start + duration, not two timestamps you must keep ordered. Choose the shape that can't build the illegal value and expose the interface callers need on top.
- **Brand semantic primitives.** `GameId` and `PlayerId` are both `Long` but must not be interchangeable: `@JvmInline value class GameId(val value: Long)`. Validate once at creation, trust the type downstream.
- **External data is untyped until parsed.** BGG XML, Gemini JSON, nav arguments, SharedPreferences, intent extras, DB rows from old versions. Have one parse function at each boundary that turns raw input into the typed model. See [Boundary Discipline](boundary-discipline.md).
- **Don't lie to the type system.** `!!`, unchecked `as` casts, `lateinit` used before init, and `@Suppress("UNCHECKED_CAST")` are latent crashes. If the compiler can't prove a fact, prove it (validate, narrow with `as?`/smart casts, refine the model) or accept the cast as a hazard.
- **Exhaustive matching is the compiler's job.** Use `when` on a sealed type or enum *as an expression* with no `else` branch, so adding a variant breaks compilation where it must be handled. An `else ->` on a sealed type throws that guarantee away.
- **Derive types from authoritative schemas.** When a Room entity, the BGG XML schema, or a theme token file defines a shape, derive from it instead of hand-rolling a parallel type. See [Encode Lessons in Structure](encode-lessons-in-structure.md).
- **Strengthen a type only where partiality appears.** A `!!`, `requireNotNull`, `error("should never happen")`, or null check marks where a type is too weak. Push that check up into the type, then stop. The goal is tracking the cases each call site must handle, not describing data as precisely as possible. Prefer total functions: sum of an empty list is 0 so it takes a plain `List`; "first game" of an empty list has no answer, so it demands a non-empty type (or returns `null` honestly).

**The tests:**
- "Can I write a comment explaining when this combination of fields is valid?" If yes, split it into a sealed type.
- "Do two parameters share a primitive type but mean different things?" Use value classes.
- "Where did this `!!`/`as`/`requireNotNull` come from?" Trace it to the boundary and validate there.
- "If a variant is added next month, will the compiler show where to add a case?" If not, the `when` isn't exhaustive.
- "Does this type duplicate a shape another file owns?" Derive instead.
- "Am I strengthening this type to keep an operation total, or just to be more precise?" If nothing would otherwise crash, keep the plain type.
