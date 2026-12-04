# Builder Tier 0 Linters (`lints/builder/`)

Tier 0 mechanical enforcement for `builder` and every `builder-*` sub-role (`agent_type == "builder"` or `agent_type.startswith("builder-")`).

## Layout
- `python/` — `python-lint-hook.py` runs `ruff` with `--config ruff.toml --ignore-noqa` plus three stdlib AST checks (`CUSTOM-FROZEN`, `CUSTOM-PROBE`, `CUSTOM-MUTARG`).
- `rust/` — `rust-lint-hook.py` scans `.rs` files for `#[allow(` / `#[expect(` / `#![allow(` / `#![expect(` attributes and runs `cargo clippy` with `CLIPPY_CONF_DIR` pointing to `clippy.toml` and flags loaded from `lints.txt`.
- `ts-js/` — `ts-js-lint-hook.py` runs `eslint` with `--no-config-lookup --no-inline-config -c eslint.config.mjs` and `tsconfig.lint.json` fallback typing.
- `rule-notes.tsv` — Tab-separated remediation catalog (`rule\tconcept\tremediation`) for high-frequency denies.

## Option 1 Universal Zero Suppressions
Suppressed or bypassed lints are denied across all three languages:
- **Python:** `--ignore-noqa` ignores `# noqa`; `PGH003` bans blanket `type: ignore`.
- **TS/JS:** `--no-inline-config` ignores `eslint-disable`; `@typescript-eslint/ban-ts-comment` bans `@ts-ignore` / `@ts-expect-error` / `@ts-nocheck`.
- **Rust:** `rust-lint-hook.py` rejects `#[allow(...)]`, `#[expect(...)]`, `#![allow(...)]`, and `#![expect(...)]` with exit `2`, backed by `clippy::allow_attributes` and `unfulfilled_lint_expectations` in `lints.txt`.

When a lint rule and ticket requirements cannot both hold, the builder must **stop and report** the denied text and broken rule in its hand-back rather than suppressing or working around the check.

## Future Jev-Router Deny-Remediation Integration
`rule-notes.tsv` seeds concise `(rule, concept, remediation)` rows for high-frequency Tier 0 denies (`B006`, `B023`, `BLE001`, `CUSTOM-FROZEN`, `CUSTOM-MUTARG`, `clippy::unwrap_used`, `clippy::disallowed_types`, `functional/no-throw-statements`, `@typescript-eslint/return-await`, `@typescript-eslint/no-floating-promises`). Post-edit hooks or a future Jev-router wrapper can join a denied rule ID against `rule-notes.tsv` on exit `2` to attach exact remediation guidance inline without bloating the builder's Tier 1 system prompt.

## Next-Step Tier 0 Consolidation Handoff
A standalone 187-rule, tool-agnostic linter & anti-bypass catalog (`/Users/christopherdrakegriffith/code/lint-rules-agnostic`, commit `b4bbba6`: `rules.json`, `runner/lint_runner.py` with `FIX:` + `ANTI-BYPASS:` enrichment, `common/suppression_guard.py`, `common/protected_paths_guard.py`, and Claude Code/Antigravity/Codex/git/CI adapters) was handed off on 2026-12-04 to supersede `rule-notes.tsv` and unify Tier 0 enforcement across harnesses after compaction.
