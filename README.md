# roles-core

Modular agent roles, epistemic sub-roles, progressive-disclosure skill trees, and two-tier routing (deterministic code + Jev ad-hoc classification) for **Claude Code**, **Google Antigravity**, and **OpenAI (Codex CLI, ChatGPT & Agents SDK)**.

Roles stay small in context by loading specialized `SKILL.md` procedures **on demand by path** rather than stuffing every methodology into every prompt. Core roles cross-delegate with bounded spawn caps and unbiased handoffs.

---

## Core Roles

### Experimental & Quantitative Stack (`microlab`, to be posted soon)
* **`analyst`** ([`roles/analyst/analyst.md`](roles/analyst/analyst.md)) — Owns observational data analysis, probability modeling, statistical inference (IID checks, MoM/MLE, regression, causal inference, partial pooling, stochastic models, and simulation), and study objective/loss definitions. Used inside **`microlab`** (to be posted soon) to formalize scoring formulas, measure world noise/base rates, and run pre-registered fit checks. Always reports do-nothing baselines and explicit IID/dependence checks.
* **`ml`** ([`roles/ml/ml.md`](roles/ml/ml.md)) — Trains, tunes, and evaluates predictive models that must generalize to future data, climbing from linear baselines through trees and probabilistic models to pretrained/LoRA adaptation. Used inside **`microlab`** (to be posted soon) for hyperparameter grids, model fits, leak-audited held-out evaluation, shift classification, and conformal prediction intervals. Hands causal/objective questions back to `analyst` and randomized arm trials to `experimenter`.
* **`experimenter`** ([`roles/experimenter/experimenter.md`](roles/experimenter/experimenter.md)) — Designs, sizes, executes, and reads out randomized trials, A/B tests, and agent-harness compare/estimate studies by rules frozen before the run. Used inside **`microlab`** (to be posted soon) to drive `lab new`, `lab plan`, `lab check`, `lab run`, and `lab verdict` / `lab estimate` with mandatory null arms (`Q66`), A/A noise bands, and three-way verdicts (`keep`, `cut`, `unresolved`).

### Software Delivery Stack (`microfactory`, to be built soon)
* **`builder`** ([`roles/builder/builder.md`](roles/builder/builder.md)) — Pre-PR senior software engineer that takes one GitHub ticket in an isolated worktree and returns one tested branch with functional, local, dependency-lean code. Used within **`microfactory`** (to be built soon) alongside code-graph lookups (`codegraph`) and pre-PR validation chains. Never reviews, queues, or merges its own branches.
* **`reviewer`** ([`roles/reviewer/reviewer.md`](roles/reviewer/reviewer.md)) — Post-PR reviewer and queue gatekeeper that validates a builder hand-back, opens and queues its PR, and runs independent code/repo reviews only on explicit request. Used within **`microfactory`** (to be built soon) to keep PR opening, defect review, and landing strictly separated from implementation. Never edits code, approves, merges, or deploys.

### Supporting Specialists
* **`engineer`** ([`roles/engineer/engineer.md`](roles/engineer/engineer.md)) — Simplification and cycle-time specialist that applies a five-step reduction protocol to specs, workflows, role files, and processes. Proposes concrete cuts with measured savings and never edits another author's draft without approval.
* **`scout`** ([`roles/scout/scout.md`](roles/scout/scout.md)) — Read-only pre-wave ticket sizer that inspects target files and returns tier, write set, verification command, and undeclared dependency edges for the wave allocator. Never edits files or dispatches build work.
* **`recon`** ([`roles/recon/recon.md`](roles/recon/recon.md)) — Fast read-only codebase and file sweeper that returns grounded counts, paths, and line numbers instead of raw file dumps. Enforces explicit unit/enumerator counts and a positive control on every sweep.
* **`verify`** ([`roles/verify/verify.md`](roles/verify/verify.md)) — Adversarial verifier that re-derives claims, PR checks, measurements, or worker reports from scratch using its own commands and ignores producer evidence.
* **`finder`** ([`roles/finder/finder.md`](roles/finder/finder.md)) — Public web-search seat with zero filesystem or vault access that answers one scoped research question with verified URLs and direct quotes.

---

## Sub-Roles: Concept & Roster

### Why Sub-Roles Exist (Top-Down Framing vs. Bottom-Up Skills)
A **role / sub-role** is a top-down epistemic boundary that decides *how an agent thinks, what data it is allowed to see, and what it must refuse to touch* **before** it opens any procedural reference. A **`SKILL.md`** is bottom-up procedural expertise read on demand once the framing is set. Splitting `analyst` and `ml` into epistemic sub-roles enforces anti-leakage walls (the agent that defines a loss never tunes against it; the agent that fits a model never opens the held-out split), while keeping method skills shared across children to prevent duplication and context bloat.

### Sub-Role Roster (One-Line Summary Each)
* **`analyst-objective`** ([`subroles/analyst/objective.md`](subroles/analyst/objective.md)) — Writes the study's scoring/loss formula, symbol table, and sizing inputs before any data is read, and tunes nothing.
* **`analyst-measure`** ([`subroles/analyst/measure.md`](subroles/analyst/measure.md)) — Estimates world quantities nobody chose (noise terms $s^2, w^2$, base rates, label error, cost ratios) with uncertainty intervals and both-ends decision checks.
* **`analyst-fit-check`** ([`subroles/analyst/fit-check.md`](subroles/analyst/fit-check.md)) — Audits whether a loss or model form written by another role actually fits the data using a failure check hashed before exploring.
* **`ml-tune`** ([`subroles/ml/tune.md`](subroles/ml/tune.md)) — Selects which block or model settings earn trials and defines the pre-registered grid, indifference margin, and tie rule against a frozen loss.
* **`ml-fit`** ([`subroles/ml/fit.md`](subroles/ml/fit.md)) — Trains models on the explore/training split only (climbing linear $\to$ trees $\to$ probabilistic/neural) and hands off a reproducible rebuild script without reading held-out scores.
* **`ml-evaluate`** ([`subroles/ml/evaluate.md`](subroles/ml/evaluate.md)) — Owns held-out splits, leak checks, baseline comparisons, and calibration/uncertainty scoring for models it did not train.
* **`builder-model`** ([`subroles/builder/model.md`](subroles/builder/model.md)) — Owns domain algebra, closed ADTs, invariant-enforcing constructors, associative summary monoids, effect ADTs, precision data comments, and schema evolution.
* **`builder-core`** ([`subroles/builder/core.md`](subroles/builder/core.md)) — Owns referential transparency, pure `step(state, event)` transitions, 2-caller parametric abstractions, weakest-sufficient sequencing, pull transducers, single-pass fusion, and APOSD cohesion.
* **`builder-edge`** ([`subroles/builder/edge.md`](subroles/builder/edge.md)) — Owns deep public interfaces, boundary parsing, effect ADT interpretation, aggregated D8 error handling, bracketed resource safety, and crash-safe persistence.
* **`builder-verify`** ([`subroles/builder/verify.md`](subroles/builder/verify.md)) — Owns mock-free literal core tests, pure in-memory effect interpreters, algebraic law / `Proved` checks, 1-worker bounded-pool deadlock & early-halt tests, and benchmark gates.
* **`builder-rust`** ([`subroles/builder/builder-rust.md`](subroles/builder/builder-rust.md)) — Tier 2 Rust production overlay pairing `lints/builder/rust/` (`clippy.toml` + `lints.txt` + Option 1 zero-suppression scan) with ownership, `serde` edge DTOs, and `tokio` cancellation hygiene.
* **`builder-python`** ([`subroles/builder/builder-python.md`](subroles/builder/builder-python.md)) — Tier 2 Python production overlay pairing `lints/builder/python/` (`ruff.toml` + AST checks + `--ignore-noqa`) with frozen dataclasses, `Ok`/`Err`, `TaskGroup`/`ExitStack`, and C-ext boundary rules.
* **`builder-ts-js`** ([`subroles/builder/builder-ts-js.md`](subroles/builder/builder-ts-js.md)) — Tier 2 TypeScript/JavaScript production overlay pairing `lints/builder/ts-js/` (`eslint.config.mjs` + `tsconfig.lint.json` + `--no-inline-config`) with strict typing, bounded async, and ESM/CJS hygiene.
* **`reviewer-model`** ([`subroles/reviewer/model.md`](subroles/reviewer/model.md)) — Reviewer Set B+ seat auditing closed ADTs, smart constructors, summary monoids, effect ADTs, wire precision, and forward/backward schema evolution (zero linting).
* **`reviewer-core`** ([`subroles/reviewer/core.md`](subroles/reviewer/core.md)) — Reviewer Set B+ seat auditing referential transparency, pure `step(state, event)` transitions, parametricity, stack safety, sequencing/fusion, and APOSD cohesion (exempts `codegraph-fp` `PROVEN` units and Tier 0 lints).
* **`reviewer-edge`** ([`subroles/reviewer/edge.md`](subroles/reviewer/edge.md)) — Reviewer Set B+ seat auditing deep interfaces, boundary parsing, D8 error boundaries, resource/concurrency/persistence/isolation safety, security checklist, and polyglot FFI seams.
* **`reviewer-verify`** ([`subroles/reviewer/verify.md`](subroles/reviewer/verify.md)) — Reviewer Set B+ seat auditing test integrity/anti-gaming, mock-free literal core tests, effect-interpreter tests, algebraic laws, 1-worker deadlock/cleanup proofs, D9 benchmarks, and comment hygiene.
* **`reviewer-spec`** ([`subroles/reviewer/spec.md`](subroles/reviewer/spec.md)) — Orthogonal reviewer seat auditing diff adherence against branch blueprints and multi-box `Done when` criteria without mixing design or style smells.
* **`reviewer-rust`** ([`subroles/reviewer/reviewer-rust.md`](subroles/reviewer/reviewer-rust.md)) — Tier 2 zero-lint Rust review overlay auditing semantic ownership, `tokio` cancellation safety, `serde` ingress vs persisted DTO evolution, and `unsafe` soundness.
* **`reviewer-python`** ([`subroles/reviewer/reviewer-python.md`](subroles/reviewer/reviewer-python.md)) — Tier 2 zero-lint Python review overlay auditing semantic immutability, typing discipline, C-extension/numpy boundaries, `TaskGroup`/`ExitStack`, and mock-free literal core tests.
* **`reviewer-ts-js`** ([`subroles/reviewer/reviewer-ts-js.md`](subroles/reviewer/reviewer-ts-js.md)) — Tier 2 zero-lint TypeScript/JavaScript review overlay auditing semantic narrowing, bounded async, `Map` serialization, ESM/CJS hygiene, and plain-JS safety.

---

## Anti-Context-Bloat Skill Access Trees

Skills stay off the default system prompt and are loaded strictly by path when their trigger line matches the work. Shared method skills live once on disk and are referenced across roles and sub-roles.

### `analyst` & Sub-Roles (`analyst-objective`, `analyst-measure`, `analyst-fit-check`)
```text
analyst (parent)
├── subroles (inherit parent rules + shared skills, enforce epistemic walls)
│   ├── analyst-objective   ──► decision-analysis, probability-models, data-architect
│   ├── analyst-measure     ──► probability-models, parameter-estimation, partial-pooling,
│   │                           hypothesis-testing (cross-role), simulation, survival
│   └── analyst-fit-check   ──► regression/diagnostics, probability-models, parameter-estimation,
│                               ml/evaluation (cross-role), change-points
└── roles/analyst/skills/ (22 on-demand SKILL.md modules)
    ├── probability-models/       # joint/marginal/conditional, Bayes, Gaussian/core families, IID
    ├── parameter-estimation/     # MoM, MLE, Fisher info, Delta method, LRT, CIs
    ├── regression/               # intervals, categories, curves-interactions, diagnostics, selection, time-series
    ├── causal-inference/         # did, discontinuity, instruments, matching, synthetic, uplift
    ├── partial-pooling/          # empirical-bayes, multilevel, bayesian, ranking
    ├── decision-analysis/        # trees, sensitivity, information, risk, criteria, curves
    ├── forecasting/              # smoothing, arima
    ├── change-points/            # control-charts, spc, search, known-date
    ├── simulation/               # monte-carlo, discrete-event, inputs, arrivals, output-analysis
    ├── stochastic-models/        # arrivals, queues, markov-chains, ctmc
    ├── process-flow/             # littles-law, finite-buffers, batching, sequencing
    ├── survival/                 # kaplan-meier, cox, parametric, competing
    ├── clustering/               # partition, hierarchy, density, mixture
    ├── information-measures/     # entropy, divergence, dependence, vendi
    ├── linear-programming/       # sensitivity, integer, network, piecewise
    ├── matching/                 # assignment, packing, stable, scheduling
    ├── inventory/                # newsvendor, eoq, safety-stock, lot-sizing, bullwhip
    ├── networks/                 # paths, flows, matching, routing, location, centrality
    ├── unstructured-features/    # text-vectors, labeling, correction, media
    ├── data-architect/
    ├── anonymize/
    └── brainstorm/
```

### `ml` & Sub-Roles (`ml-tune`, `ml-fit`, `ml-evaluate`)
```text
ml (parent)
├── subroles (inherit parent rules + anti-leakage split walls)
│   ├── ml-tune             ──► evaluation, tabular, analyst/decision-analysis
│   ├── ml-fit              ──► tabular, pretrained, generalization, analyst/{forecasting,clustering,
│   │                           partial-pooling,stochastic-models,unstructured-features}
│   └── ml-evaluate         ──► evaluation (cost-threshold, selective-labels), generalization,
│                               analyst/{probability-models,parameter-estimation}
└── roles/ml/skills/ (4 native + 7 cross-role analyst skills)
    ├── evaluation/               # splits, leaks, baselines, cost-threshold.md, selective-labels.md
    ├── generalization/           # ML cycle, loss-likelihood bridge, learning curves, shift, conformal CIs
    ├── tabular/                  # linear -> GBDT climb, encoding, permutation/SHAP
    ├── pretrained/               # prompt -> probe -> LoRA -> fine-tune (Apple Silicon MPS/MLX)
    └── [cross-role reads from roles/analyst/skills/]
        ├── probability-models/
        ├── parameter-estimation/
        ├── forecasting/
        ├── clustering/
        ├── partial-pooling/
        ├── stochastic-models/
        └── unstructured-features/
```

### `experimenter` (Does Not Split — Drives `microlab`)
```text
experimenter
└── roles/experimenter/skills/ (11 native + 7 cross-role analyst skills)
    ├── scale-pick/               # choose 1-account vs few vs thousands design
    ├── experiment-design/        # power, blocking, CUPED, stopping & verdict rules
    ├── hypothesis-testing/       # IID/cluster checks, permutation/Welch, TOST, Holm & BH-FDR
    ├── study-design/             # agent context/harness study spec & noise-band protocol
    ├── block-study/              # microlab compare workflow (lab new compare -> verdict, null arm)
    ├── number-study/             # microlab estimate workflow (measure & tune -> params.json)
    ├── model-trials/             # multi-arm model/prompt/role scoring
    ├── live-ab/                  # real-user posts, ads, pricing tests
    ├── label-set/                # building & freezing audited label sets
    ├── scorer-build/             # mutant-checked scorer validation (check_scorer.py)
    ├── source-check/             # benchmark/repo contamination & cutoff audit
    └── [cross-role reads from roles/analyst/skills/]
        ├── probability-models/
        ├── parameter-estimation/
        ├── simulation/
        ├── decision-analysis/
        ├── partial-pooling/
        ├── data-architect/
        └── anonymize/
```

### `builder`, `reviewer`, `scout` (`microfactory` Stack)
The builder stack uses a **3-tier architecture**:
- **Tier 0 (`lints/builder/{python,rust,ts-js}/` + `rule-notes.tsv`):** Cast-wide post-edit hooks for `builder` and `builder-*`, enforcing **Option 1 universal zero suppressions** (`--ignore-noqa`, `--no-inline-config`, and `#[allow]`/`#[expect]` file scan).
- **Tier 1 (`roles/builder/builder.md` + Set B+ sub-roles):** Language-agnostic functional core + anti-gaming root and the 4 Set B+ seats (`builder-model`, `builder-core`, `builder-edge`, `builder-verify`).
- **Tier 2 (`subroles/builder/builder-{rust,python,ts-js}.md` + `ROUTING.md`):** Thin bottom-up production language overlays injected deterministically by write-set extension before the run.

**Skill-hygiene boundary & allocation:** Keep procedural skills lean (1–2 non-conflicting tools per phase) and allocate sub-role-specific skills strictly to their seat so parallel Set B+ seats overlap only at `builder.md` root. `codebase-design` (incl. `DESIGN-IT-TWICE.md`) was consolidated into `software-design-doctrine` and archived beside `engineering-principles` under `archive/builder-skills/`.

```text
builder
├── Tier 0: lints/builder/{python,rust,ts-js}/ + rule-notes.tsv
├── Tier 1 (Set B+ sub-roles):
│   ├── builder-model             ──► (uses root doctrine; no dedicated skill)
│   ├── builder-core              ──► fp-deep-patterns (on-demand for combinator/streaming libraries)
│   ├── builder-edge              ──► (uses root doctrine; no dedicated skill)
│   └── builder-verify            ──► tdd, blast-radius
├── Tier 2 (ROUTING.md overlays): builder-rust, builder-python, builder-ts-js
└── roles/builder/skills/ (Root-level workflow & decision skills)
    ├── ticket/                   # end-to-end worktree ticket build workflow
    ├── blueprint-architect/      # pre-build Types / Core / Edge plan
    ├── software-design-doctrine/ # single ratified doctrine (D0–D9, D2 Design-It-Twice, D4 Deletion Test, D8 overridden)
    ├── deslop/                   # pre-handback diff cleanup
    ├── make-pr-easy-to-review/   # pre-handback reviewer guidance
    ├── tdd/                      # allocated to builder-verify
    ├── blast-radius/             # allocated to builder-verify
    └── fp-deep-patterns/         # allocated to builder-core (on-demand only; never a child sub-role)

reviewer
├── Tier 0 Exemption: skips lints/builder/* (permission-scoped to builder*) & codegraph-fp PROVEN units
├── Tier 1 (PR-Adaptive Set B+ + Spec via subroles/reviewer/ROUTING.md):
│   ├── reviewer-model            ──► domain algebra, ADTs, monoids, persisted/wire schema evolution
│   ├── reviewer-core             ──► RT purity, step transitions, stack safety, fusion, APOSD cohesion
│   ├── reviewer-edge             ──► D3/D7/D8 seams, concurrency/persistence/isolation, security & FFI
│   ├── reviewer-verify           ──► anti-gaming, mock-free core tests, laws, deadlocks, D9 & comments
│   └── reviewer-spec             ──► orthogonal blueprint / multi-box Done-when adherence (opt-in)
├── Tier 2 (Zero-Lint ROUTING.md overlays): reviewer-rust, reviewer-python, reviewer-ts-js
└── roles/reviewer/skills/
    ├── sf-code-review/           # single branch/PR defect review
    ├── whole-repo-review/        # multi-lane repository audit
    └── session-retro/            # session retrospective

scout
└── roles/scout/skills/
    ├── how/                      # read-only codebase walkthroughs
    └── codebase-mapper/          # CODEBASE_MAP.md staleness/coverage checks
```

---

## Invocation Model: Tier 1 Roles, Helper Seats & Routers

Understanding **who invokes what** keeps roles predictable across every runtime:

| Layer | Seats | How It Is Invoked |
|---|---|---|
| **Tier 1 Primary Roles** | `experimenter`, `analyst`, `ml`, `builder`, `reviewer`, `engineer` | **Invoked manually by you** — via CLI flag (`claude --agent experimenter`, `claude --agent analyst`), by asking your main session to invoke the role, or at fixed **`microfactory`** pipeline points (`builder` / `reviewer`). |
| **Helper Seats** | `scout`, `recon`, `verify`, `finder` | Follow the exact same role/skill principles as Tier 1, but are **primarily invoked as subagents** by Tier 1 roles (or the main session) rather than started manually as standalone top-level sessions. |
| **Builder Sub-Roles & Overlays** | Tier 1 Set B+: `builder-{model,core,edge,verify}`; Tier 2 Overlays: `builder-{rust,python,ts-js}` | Set B+ seats selected via `jev-route` / panel dispatch; Tier 2 language overlays injected deterministically by write-set extension (`subroles/builder/ROUTING.md`), guarded cast-wide by Tier 0 `lints/builder/`. |
| **Reviewer Sub-Roles & Overlays** | Tier 1 Set B+ + Spec: `reviewer-{model,core,edge,verify,spec}`; Tier 2 Overlays: `reviewer-{rust,python,ts-js}` | Selected PR-adaptively from touched diff surfaces (`subroles/reviewer/ROUTING.md` / `jev-route`); Tier 2 zero-lint overlays injected deterministically by changed-file extension; enforced as read-only leaf seats by `hooks/agent-perms.py`. |
| **Tier 2 Research Sub-Roles** | `analyst-{objective,measure,fit-check}`, `ml-{tune,fit,evaluate}` | Activated deterministically by stage routing (`microlab` / `comms`) or selected via `jev-route` on ad-hoc prompts. |

**Important boundary — routers recommend, they do not self-spawn:**
* **`microlab` (`lab next <study> --json`)** starts **no** agents on its own. It reads the hashed files on disk and deterministically names *which* Tier 1 role, Tier 2 sub-roles, team mode, and count `n` belong to the current stage so you, a post-grill hook, or `comms` invoke the right roster without guessing.
* **`microfactory`** (to be built soon) is the outer software orchestrator that launches Tier 1 `builder`, `reviewer`, and `scout` seats at fixed ticket/PR pipeline checkpoints.
* **`jev-route`** is the single **ad-hoc CLI router** used when you prompt a general main session *without* passing `--agent <role>` or naming the exact sub-role/panel size (and called by `microlab`'s `lab how`) — it classifies `{ role, subroles[], overlays?, mode, n, comms_protocol }` in ~150–200 ms without loading the full catalog into context.

---

## Auto-Activation & Two-Tier Routing

Inside any `microlab` study folder, deterministic `lab next <study> --json` is authoritative and never replaced by Jev (`microlab` is the harness for `experimenter`, `analyst`, and `ml`; `microfactory` is the harness for `builder` and `reviewer`). Use `jev-route` / `lab how` only for open-ended ad-hoc requests outside a frozen study stage.

1. **Deterministic Code Routing (inside `microlab`):**
   Run `lab next <study> --json`. `microlab` reads hashed study artifacts on disk (`study.toml`, `needs.json`, `check.json`, `env-review.json`, `versions.json`, `run.json`) and deterministically emits the exact step, tag (`auto | owner | role`), `role`, `subroles[]`, `mode`, `n`, `comms_protocol`, and `spec_open_first` (e.g., post-grill $\to$ `["analyst-objective", "experimenter"]`; locked measured+tuned needs $\to$ `["analyst-measure", "ml-tune"]`; dry-passed missing `env-review.json` $\to$ `3x experimenter` under `homogeneous` + `blind-parallel-then-synthesize`).
2. **Ad-Hoc Classifier Routing (via Jev — [`bin/jev-route.py`](bin/jev-route.py)):**
   For open-ended requests outside a frozen study stage, call `jev-route "<request>"` (or `lab how "<request>"`). One unified Jev router covers both `microlab` ad-hoc and general routing (no second router needed). In one ~150–350 ms call to TypeSafe's Jev classifier (`jev-1.14.0`, 5 s timeout, deterministic local fallback if offline/unconfigured, automatic token-shape secret withholding), it returns:
   ```json
   {
     "source": "jev",
     "model": "jev-1.14.0",
     "latency_ms": 180,
     "role": "analyst",
     "subroles": ["analyst-objective", "analyst-measure", "analyst-fit-check"],
     "mode": "heterogeneous",
     "n": 3,
     "comms_protocol": "blind-commit-then-1-round-comms",
     "reason": ""
   }
   ```
   * **`mode = "homogeneous"` ($N$ identical blind runs of ONE role or ONE same subtype $\to$ trace-level synthesizer):** e.g., `3x analyst-measure`, `3x ml-evaluate`, or `3x experimenter` (`subroles` holds the single repeated specialist) for high-variance single-objective judgment, PR defect hunting, or spec auditing (*Parallel Synthesis*, `arXiv:2606.14672v1`).
   * **`mode = "heterogeneous"` ($N=2\text{–}5$ distinct complementary sub-roles):** e.g., `["analyst-objective", "analyst-measure", "analyst-fit-check"]` for epistemic separation, the 4-seat Set B+ builder split `["builder-model", "builder-core", "builder-edge", "builder-verify"]`, or PR-adaptive `reviewer-{model,core,edge,verify,spec}` (with any Tier 2 language overlays in `"overlays"` via `ROUTING.md` so they never evict a seat), enforcing blind commits before bounded 1-round `comms` critique (`blind-commit-then-evidence-gated-union` for reviewer panels).

---

## Setup on Your Own Machine

### 1. Clone and install roles for Claude Code
```bash
git clone https://github.com/cdgriffith10/roles-core.git
cd roles-core

# Copy roles + skills into ~/.claude/roles/ and symlink into ~/.claude/agents/
mkdir -p ~/.claude/roles ~/.claude/agents ~/.claude/bin ~/.claude/hooks
cp -R roles/* ~/.claude/roles/
for r in analyst ml experimenter engineer builder scout; do
  ln -sf "../roles/$r/$r.md" "$HOME/.claude/agents/$r.md"
done
for a in reviewer recon verify finder; do
  cp "roles/$a/$a.md" "$HOME/.claude/agents/$a.md"
done
```

### 2. Install the anti-reckless subagent permission hook (Claude Code)
```bash
cp hooks/agent-perms.py ~/.claude/hooks/agent-perms.py
chmod +x ~/.claude/hooks/agent-perms.py
```
Register `~/.claude/hooks/agent-perms.py` as a `PreToolUse` hook matching `Bash|Agent|Task|Edit|Write|MultiEdit` in `~/.claude/settings.json`. It allows core roles to cross-delegate (`builder` $\to$ `builder-*`, `reviewer` $\to$ `reviewer-*`), enforces `reviewer-*` sub-roles as strict read-only leaf seats (denying file edits, git writes, pushes, GitHub writes, and nested spawns), blocks external-channel seats (`messenger`, `social-poster`, `crm`), and caps spawns (`SUBAGENT_MAX = 6`, `FINDER_MAX = 3`, `RECON_MAX = 3`).

### 3. Sync roles into Google Antigravity (`drake-roles` plugin)
```bash
cp bin/agy-roles-sync.py ~/.claude/bin/agy-roles-sync.py
python3 ~/.claude/bin/agy-roles-sync.py
```
This generates `~/.gemini/config/plugins/drake-roles/agents/*.md`, mapping Claude Code `Agent` grants directly to Antigravity's `[invoke_subagent, send_message, manage_subagents]`.

### 4. Set up for OpenAI (Codex CLI & ChatGPT / Agents SDK)
* **Codex CLI (`~/.codex/`):**
  ```bash
  mkdir -p ~/.codex/skills ~/.codex/roles
  cp AGENTS.md ~/.codex/AGENTS.md
  cp -R roles/* ~/.codex/roles/
  # Codex discovers SKILL.md folders directly under ~/.codex/skills/:
  for d in roles/*/skills/*; do
    [ -f "$d/SKILL.md" ] && cp -R "$d" ~/.codex/skills/
  done
  ```
  Invoke any Tier 1 role manually by prepending its `.md` file to a `codex` / `codex exec` session (or keeping it in your workspace `AGENTS.md`), and let Codex call `~/.claude/bin/jev-route "<request>"` or `lab next <study> --json` from its shell tool before spawning sub-tasks.
* **ChatGPT (Custom GPTs / Projects) & OpenAI Agents SDK:**
  * Paste a Tier 1 role `.md` (or Tier 2 sub-role `.md` + its parent `.md`) directly as the Custom GPT / Project / `Agent(instructions=...)` system prompt.
  * Attach **only** the `SKILL.md` files listed in that role's tree above (never upload every skill across all roles — that defeats anti-context-bloat).
  * In the OpenAI Agents SDK, expose `bin/jev-route.py` as a lightweight triage tool on your top-level orchestrator `Agent` so ad-hoc requests return `{ role, subroles[], mode, n, comms_protocol }` before handing off to specialized `Agent` instances or running 3 blind parallel workers into a synthesizer `Agent`.

### 5. Enable the Jev ad-hoc router (symlink to prevent drift; only the API key stays outside `roles-core`)
```bash
chmod +x bin/jev-route.py bin/jev-route
ln -sf "$PWD/bin/jev-route" ~/.claude/bin/jev-route
ln -sf "$PWD/bin/jev-route.py" ~/.claude/bin/jev-route.py
ln -sf "$PWD/bin/test_jev_route.py" ~/.claude/bin/test_jev_route.py
ln -sf "$PWD/docs/JEV-ROUTER.md" ~/.claude/bin/JEV-ROUTER.md

# Set TYPESAFE_API_KEY in ~/.secrets/models.env (mode 600) or export per command:
~/.claude/bin/jev-route "Run 3 experimenters to audit this study spec"
```
Without `TYPESAFE_API_KEY` (or on >5 s timeout), `jev-route.py` returns a deterministic local fallback (`"source": "fallback"`) without failing.

### 6. Run the test suite
```bash
./ci.sh
```
