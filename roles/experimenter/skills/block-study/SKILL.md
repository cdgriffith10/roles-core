---
name: block-study
description: Drive a microlab compare study (`lab new compare`, `plan`, `check`, `run`, `verdict`) to test whether an instruction block, skill, retrieval layer, tool, lint hook or gate earns its place against a null arm.
---

Read `~/.claude/roles/experimenter/skills/study-design/SKILL.md` first. Use this skill whenever running or preparing a `compare` study in `~/code/microlab` (SPEC section 7).

1. **Scaffold & write `study.toml`:**
   - Run `lab new compare <name>` inside the microlab root.
   - Fill `kind` (`agent` or `call`), `source`, `tasks` (prefer a seeded dev/held-out split via `{ split = "dev", seed = ... }`), `[harness]`, `[stack]`, `[[arm]]`, `[compare]`, `[rule]`, `[plan]`, `[spend]`, `[canary]`.
   - **Mandatory null arm (Q66):** every deciding block in `[compare].decides` must be paired against (or also tested against in `also_beats`/`pairs`) a true **null arm** (`remove = ["<block>"]` or `bare` with the block omitted — never a placebo swap alone), unless Drake signs a `[[waive]]` entry (`check = "null_arm"`, `by = "Drake"`, `reason = "..."`). `lab plan` refuses studies without one.
   - Include an identical A/A pair (`[compare].aa = ["full_a", "full_b"]`) to measure the noise band empirically.
2. **Plan & resolve prerequisites:**
   - Run `lab plan <name>`. Inspect `needs.json`, the trial count, the cost estimate, and every default in force.
   - If `needs.json` shows `locked = true` (measured/tuned parameters or required verdicts missing), hand `study.toml` + `needs.json` to `analyst` (and `ml` for grids/fits) via the orchestrator or subagent call. Run prerequisite `estimate` studies (`number-study`) before unlocking the compare study.
   - Ask Drake to approve `<NAME>.md`, the canary cap, and the run cap before any paid trial.
3. **Preflight checks (`lab check`):**
   - Run `lab check <name> --dry` first (zero model spend: validates schema V-D01..V-D09, static checks, oracle pass D04, do-nothing fail D05, leak check S05, and container reachability V-S06).
   - Hand `study.toml`, dry outputs, and built parts to a **fresh-context experimenter** (or `verify` seat) to write `env-review.json` without anchoring on the author's reasoning.
   - Only after Drake approves the canary cap, run `lab check <name> --canary`.
4. **Run & read out:**
   - Never start `lab run <name> --cap <usd>` without Drake's explicit cap approval.
   - Let `lab next <name>` confirm the legal next step at every transition; never bypass a refusal by editing checks.
   - Run `lab verdict <name>` once trials finish. Read `verdict.json` and `report.md`: each block gets `keep`, `cut`, or `unresolved` from the frozen rule alone (never cut on an unresolved result).
5. **Confirm on held-out:**
   - Iterate on `dev` only; open `held-out` once for the final verdict and confirm cuts on the shipping model.

Done when `verdict.json` and `report.md` exist with the study hash intact, noise-band status reported, and every deciding block cleanly marked `keep`, `cut`, or `unresolved`.
