# Boundary Discipline

_Group: Architecture. Apply when: wiring validation, error handling, or framework adapters._
_Adapted from pstack by Lauren Tan (MIT); see LICENSE-pstack.md._

Put validation, type narrowing, and error handling at system boundaries. Trust internal code. Business logic lives in pure functions. The shell (Activity, Composables, Room/Retrofit/HTTP wiring) is thin and mechanical.

**Why:** Scattered validation is noisy, redundant, and gives a false sense of safety. Logic kept out of framework wiring can be unit-tested without Android, Compose, or Robolectric.

**The pattern:**
- **At boundaries** — in this app: BGG XML responses (`BggApiClient`), Gemini JSON (`GeminiClient`, `GeminiGameDataClient`), `SettingsManager` prefs, navigation arguments, user text fields, Room rows from older schema versions: validate, return errors, handle defensively.
- **Inside the system** (ViewModel, repository, utils): typed data, error propagation, no re-validation. Trust the types.
- **Across the boundary:** expose domain concepts, not the boundary's private representation. Keep general mechanism inside and special-purpose policy at the edge.

**Applications:**
- Parse raw XML/JSON into domain types (`BggGameDetails`) at the client, not in the screen.
- Validate prefs and nav args where they are read, not in each consumer.
- Don't leak transport/storage/framework types (raw XML nodes, `Cursor`, Retrofit `Response`) through the ViewModel's public surface.
- No redundant `?.`/`!!`/null checks deep in call chains when the boundary already guaranteed a value — make the type non-null instead.
- Business rules as pure Kotlin functions (like `BoardGameUtils.kt`): scoring (`bestBggMatch`), filters (Best With), date grouping. The ViewModel just calls them.

```kotlin
// Boundary: parse once
fun parseDetails(xml: String): Result<BggGameDetails> = runCatching { /* XML -> typed */ }
// Inside: pure, trusts its input
fun matchesPlayerCount(game: Game, players: Int): Boolean = players in game.minPlayers..game.maxPlayers
```

**The tests:**
- "Is this data crossing a system boundary right now?" If not, validation is redundant.
- "Can this be a pure function the shell just calls?" If yes, extract it.
