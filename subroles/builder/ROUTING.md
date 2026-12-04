# Deterministic Builder Language-Overlay Routing & Layering

Language overlays are bottom-up Tier 2 context blocks injected deterministically by the harness/router from the ticket's write-set file extensions **before** the builder starts. No model chooses which overlay to read, and no prose path hardcodes `~/.claude/` (resolve relative to the active role/plugin root or `$ROLE_SKILLS_DIR`, so both Claude Code and `agy-roles-sync.py` stay valid).

## 1. Extension-to-Overlay Routing Table
| Write-set extensions | Injected Tier 2 overlay | Tier 0 post-edit lint hook |
|---|---|---|
| `.rs` | `subroles/builder/builder-rust.md` | `lints/builder/rust/rust-lint-hook.py` (`clippy.toml` + `lints.txt`) |
| `.py`, `.pyi` | `subroles/builder/builder-python.md` | `lints/builder/python/python-lint-hook.py` (`ruff.toml` + AST checks) |
| `.ts`, `.tsx`, `.mts`, `.cts`, `.js`, `.jsx`, `.mjs`, `.cjs` | `subroles/builder/builder-ts-js.md` | `lints/builder/ts-js/ts-js-lint-hook.py` (`eslint.config.mjs` + `tsconfig.lint.json`) |
| Unlisted (`.kt`, `.sql`, `.sh`, `.toml`, `.yaml`, `Dockerfile`, `.md`, etc.) | None (fallback below) | Repo's own linters/checks only |

## 2. Polyglot & FFI Handling
- When a ticket's write-set spans multiple listed extensions (e.g., PyO3/maturin `.rs` + `.py`, napi-rs/WASM `.rs` + `.ts`, or full-stack `.py` + `.ts`), inject **every** matched language overlay in deterministic alphabetical order (`python`, `rust`, `ts-js`).
- **FFI / cross-language seam rule (appended once when >=2 language overlays inject):**
  Treat the FFI boundary as an untrusted edge on both sides: validate and convert data into plain owned values once at the boundary, never leak language-specific panics or exceptions across FFI, and map failures to explicit error codes or tagged error records.

## 3. Unlisted-Language Fallback
- For unlisted languages (Kotlin, SQL, shell, config, infra), run with `roles/builder/builder.md` (and any assigned Tier 1 Set B+ sub-role) alone plus the repo's documented standards and CI checks. Do not guess or synthesize a language overlay, and do not apply rules from another language's overlay.

## 4. Explicit 5-Tier Precedence Order
1. **Tier 0 — Post-edit lint hooks & anti-gaming rule** (`lints/builder/` — Option 1 universal zero suppressions; mechanical; stop and report on conflict).
2. **Ticket & Blueprint acceptance criteria** (approved scope and explicit package/API overrides).
3. **Tier 1 — Builder Root (`roles/builder/builder.md`) & Set B+ Sub-Roles (`subroles/builder/{model,core,edge,verify}.md`)** (pure core / thin edge, errors-as-values, 2-caller rule, no unrequested packages).
4. **Tier 2 — Injected Bottom-Up Language Overlay(s)** (`builder-rust.md`, `builder-python.md`, `builder-ts-js.md` — concrete idioms and runtime traps).
5. **Process & On-Demand Skills** (`ticket`, `tdd`, `blueprint-architect`, `software-design-doctrine`, and on-demand `roles/builder/skills/fp-deep-patterns/SKILL.md` ONLY when the ticket designs a reusable library/combinator/algorithmic core — never loaded by default and never a child sub-role).
