---
name: number-study
description: Drive a microlab estimate study (`lab new estimate`, `plan`, `check`, `run`, `estimate`) to measure a world quantity (noise, base rate, label error, cost ratio) or tune a grid of settings into `params.json`.
---

Read `~/.claude/roles/experimenter/skills/study-design/SKILL.md` first. Use this skill whenever running or preparing an `estimate` study (`measure` or `tune`) in `~/code/microlab`, including prerequisite studies that unlock a `compare` study's `needs.json`.

1. **Choose form (`measure` vs `tune`):**
   - **measure:** estimates a quantity nobody chose (variance parts `s2`/`w2`, base rate `p`, label error `e`, error cost ratio `w`). Coordinate with `analyst` (`analyst-measure`) on the target interval half-width `width`, estimator, and joint-draws structure if parameters move together.
   - **tune:** sweeps a pre-registered `[grid]` of our own settings (gate threshold, rewrite rounds, block options) against a frozen objective from `analyst` (`analyst-objective`) using `ml` (`ml-tune`) for grid sizing, indifference margin, and tie rule. Never tune against a loss that includes the tuned parameter, and never adapt the grid mid-run.
2. **Scaffold & write `study.toml`:**
   - Run `lab new estimate <name>`.
   - Fill `[[estimate]]` (`param`, `form`, `estimator`, `width`), `[compare].aa` (for agent/call studies), and `[grid]` (for `tune`).
   - For fitted estimators/scorers, respect the 3-way split: choose model form on `explore` (with failure check hashed first), run the hashed estimator once on `fit`, and score tuned picks on `validate`.
3. **Plan, check & run:**
   - Run `lab plan <name>` and check unit count, spend estimate, and scope (`scorer`, model, harness, source).
   - Run `lab check <name> --dry`, complete fresh-context `env-review.json`, get Drake's approval on caps, run `lab check <name> --canary`, then `lab run <name> --cap <usd>`.
4. **Read out & hand back to consumer:**
   - Run `lab estimate <name>` to produce `params.json` and `report.md`.
   - Verify each entry carries `value`, `low`, `high`, `upper` (required for sizing parameters like `s2`/`w2`), `status = "ok"`, and `scope`.
   - Record `params.json`'s sha256 hash into the consuming study's `[params]` table (`from = "<name>"`, `hash = "sha256:..."`) and re-run `lab plan <consumer>` to confirm `locked = false`. If the interval is too wide for the consumer's decision (check both ends of the interval), report it rather than fudging the width.

Done when `params.json` and `report.md` pass all checks, every required parameter has `status = "ok"` with its interval and scope, and the consuming study unlocks cleanly under `lab plan`.
