# Deterministic Reviewer Panel Sizing, Subset Routing & Language Overlays

Reviewer sub-roles mirror the Set B+ builder split (`model`, `core`, `edge`, `verify`) plus an optional orthogonal `spec` axis, paired with zero-lint Tier 2 language overlays (`reviewer-rust`, `reviewer-python`, `reviewer-ts-js`). Every seat is selected deterministically before the run from PR diff signals and file extensions; no model guesses which language overlay to read, and no prose path hardcodes `~/.claude/`.

## 1. PR-Adaptive Optimal Panel Size (`k*(PR)`)
Do not hard-code `k = 2` or `k = 3` identical reviewers across every ticket. Under evidence-gated union synthesis (`P0`/`P1A` with concrete evidence from any single seat blocks; `P1B`/`P2` advise):
- Identical same-model reviewers have high pairwise correlation (`rho_hom ~ 0.70`), so a 2nd/3rd duplicate run adds low marginal recall while compounding union false blocks `1 - (1 - b)^k`.
- Orthogonal Set B+ seats have near-zero overlap (`rho_het ~ 0`), activating only when a stratum's defect probability `p_j` clears the marginal break-even hurdle `p_j* = ((1 - p)(1 - b_panel) * b_j + c) / (w_j * r_spec)`.
- **Result:** Route `k = 1` broad reviewer on tiny single-layer PRs (`< 150 LOC`), `k = |S_active(PR)|` orthogonal seats (`2–4` Standards + optional `reviewer-spec`) on multi-surface PRs (portfolio average `~2.0–2.6` seats), and add a 2nd **cross-model** `reviewer-edge` seat only on high-risk (`w = 8`) auth/secrets/money/persistence edges.
- **Evidence-gating invariant:** Every seat must hold per-seat false blocks `b <= 0.03` by exempting Tier 0 lints and requiring `file:line`, a quoted hunk, and a concrete broken invariant for every `P0`/`P1A` block.

## 2. Deterministic Surface-to-Subrole Triggers (`$0` Pre-Dispatch)
Compute from `git diff --stat`, changed paths, AST/symbol headers, `codegraph-fp` layer tags, and ticket/blueprint metadata before spawning seats:

| Deterministic PR Signal | Active Reviewer Seat |
|---|---|
| `LOC_changed < 150` AND `<= 1` non-test layer AND no security/schema/FFI signal AND `<= 1` `Done when` box | **Fast-path (`k = 1`, `mode = "single"`):** `reviewer` (broad mode with light spec check folded in; skip Set B+ split) |
| Public/exported `struct`/`enum`/`type`/`dataclass`/`Protocol`/ADT, `TryFrom`/constructor invariant, monoid `combine`, DB migration, or persisted/wire schema changed | `reviewer-model` |
| Pure/domain module logic changed (`*-core`, pure functions, `step()`, generic/combinator code, or `>= 50` non-test LOC outside pure adapters/schemas) | `reviewer-core` |
| Boundary/I/O/HTTP/RPC/CLI/DB/fs/persistence/concurrency/async/locks/timers/auth/crypto/secrets/permissions touched, OR `>= 2` listed languages (FFI seam) | `reviewer-edge` |
| Any test file changed (`*test*`, `*_spec.*`, `tests/`), OR `>= 2` production strata active, OR benchmark/perf hot path touched, OR `asserts_removed > 0` | `reviewer-verify` |
| Blueprint in `blueprints/` or ticket has `>= 2` `Done when` boxes (outside tiny fast-path) | `reviewer-spec` |
| **High-Risk Escalation (`w = 8`):** Auth/authz, secrets/crypto, billing/money, multi-process persistence, or `>= 1,000` LOC across `>= 3` strata | Add **2nd cross-model `reviewer-edge`** (distinct model family to keep `rho_dup <= 0.35`) |

## 3. Canonical PR Archetype Routing Table
| PR Archetype | Active Sub-Roles | `k` | `mode` | Tier 2 Overlays |
|---|---|---:|---|---|
| Tiny single-layer (`< 150 LOC`, 1 box, non-sensitive) | `["reviewer"]` | 1 | `single` | Matched extension(s), alphabetical |
| Test-only / small refactor (`< 150 LOC`, no spec change) | `["reviewer-verify"]` *(or `["reviewer-core", "reviewer-verify"]` if prod `>= 150 LOC`)* | 1–2 | `single` / `heterogeneous` | Matched extension(s), alphabetical |
| Edge / adapter / persistence + tests (with blueprint) | `["reviewer-edge", "reviewer-verify", "reviewer-spec"]` | 3 | `heterogeneous` | Matched (+ FFI seam if `>= 2`) |
| Schema / ADT / API contract (model + core + tests + blueprint) | `["reviewer-model", "reviewer-core", "reviewer-verify", "reviewer-spec"]` | 4 | `heterogeneous` | Matched extension(s) |
| Multi-layer / polyglot / high-risk (`w = 8`) | `["reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify", "reviewer-spec"]` + `2nd cross-model reviewer-edge` | 5–6 | `heterogeneous` | All matched (alphabetical) + FFI seam |

## 4. Extension-to-Overlay Routing Table (Zero Linting)
| Changed-file extensions | Injected Tier 2 reviewer overlay | Exempted Tier 0 builder hook |
|---|---|---|
| `.rs` | `subroles/reviewer/reviewer-rust.md` | `lints/builder/rust/rust-lint-hook.py` |
| `.py`, `.pyi` | `subroles/reviewer/reviewer-python.md` | `lints/builder/python/python-lint-hook.py` |
| `.ts`, `.tsx`, `.mts`, `.cts`, `.js`, `.jsx`, `.mjs`, `.cjs` | `subroles/reviewer/reviewer-ts-js.md` | `lints/builder/ts-js/ts-js-lint-hook.py` |
| Unlisted (`.kt`, `.sql`, `.sh`, `.toml`, `.yaml`, `Dockerfile`, `.md`, etc.) | None (fallback below) | Repo's own linters/CI only |

- **Polyglot & FFI handling:** When a diff spans `>= 2` listed extensions, inject every matched overlay in deterministic alphabetical order (`python`, `rust`, `ts-js`), activate `reviewer-edge` for the FFI seam rule (owned-value conversion at both sides, zero cross-FFI panic/exception leaks, explicit tagged error mapping), and pass explicit `--lang` when running `codegraph-fp` / `fp-lean`.
- **Unlisted-language fallback:** Run with `roles/reviewer/reviewer.md` (and active Tier 1 Set B+ sub-roles) plus the repo's documented standards only. Never synthesize an overlay or apply another language's rules.

## 5. Precedence & Synthesis Contract
1. **Hard read-only & permission hook (`hooks/agent-perms.py`)** — reviewer sub-roles never edit files, mutate git state, push branches, write to GitHub, or spawn nested subagents.
2. **Tier 0 mechanical exemption** — skip all rules enforced by `lints/builder/` (Option 1 zero-suppression hooks) and `codegraph-fp` `PROVEN` predicates.
3. **Ticket / blueprint contract & recorded deviations** — explicit acceptance criteria and documented deviations (with reason + revisit condition) override generic smells.
4. **Tier 1 Reviewer Root (`roles/reviewer/reviewer.md`) & Active Set B+ / Spec Sub-Roles (`subroles/reviewer/{model,core,edge,verify,spec}.md`)** — blind independent passes (`comms_protocol: "blind-commit-then-evidence-gated-union"`).
5. **Tier 2 Injected Language Overlays (`reviewer-{rust,python,ts-js}.md`)** — semantic idioms and runtime/concurrency traps only.
6. **Evidence-Gated Union Synthesis** — keep every evidence-backed `P0`/`P1A` finding (even from a single minority seat); report `P1B`/`P2` advisories separately without blocking; keep Standards and Spec reports unmixed.
