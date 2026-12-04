# roles-core

Modular agent roles, epistemic sub-roles, progressive-disclosure skill trees, and two-tier routing (deterministic code + Jev ad-hoc classification) for Claude Code and Google Antigravity.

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
* **`builder-rust`** ([`subroles/builder/builder-rust.md`](subroles/builder/builder-rust.md)) — Rust step-zero language profile pairing clippy/rustc lints with concise un-lintable rules for ownership, `JoinHandle` hygiene, and local simplicity.
* **`builder-python`** ([`subroles/builder/builder-python.md`](subroles/builder/builder-python.md)) — Python step-zero language profile pairing ruff checks with concise rules against unrequested fallbacks, shims, and test weakening.
* **`builder-ts-js`** ([`subroles/builder/builder-ts-js.md`](subroles/builder/builder-ts-js.md)) — TypeScript/JavaScript step-zero language profile pairing ESLint/Oxlint checks with strict typing, boundary parsing, and zero-fallback discipline.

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
```text
builder (+ language step-zero profiles: builder-rust, builder-python, builder-ts-js)
└── roles/builder/skills/
    ├── ticket/                   # end-to-end worktree ticket build workflow
    ├── tdd/                      # red-green loop, tests.md, mocking.md
    ├── blueprint-architect/      # blueprint templates
    ├── codebase-design/          # DESIGN-IT-TWICE.md, DEEPENING.md
    ├── software-design-doctrine/ # house engineering invariants
    ├── engineering-principles/   # 24 focused reference principles
    └── deslop/                   # diff cleanup before PR hand-back

reviewer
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

## Auto-Activation & Two-Tier Routing

To avoid stuffing every role and sub-role description into the main agent's context window, routing uses **two layers**:

1. **Deterministic Code Routing (inside `microlab`):**
   Run `lab next <study> --json`. `microlab` reads hashed study artifacts on disk (`study.toml`, `needs.json`, `check.json`, `env-review.json`, `versions.json`, `run.json`) and deterministically emits the exact step, tag (`auto | owner | role`), `role`, `subroles[]`, `mode`, `n`, `comms_protocol`, and `spec_open_first` (e.g., post-grill $\to$ `["analyst-objective", "experimenter"]`; locked measured+tuned needs $\to$ `["analyst-measure", "ml-tune"]`; dry-passed missing `env-review.json` $\to$ `3x experimenter` under `homogeneous` + `blind-parallel-then-synthesize`).
2. **Ad-Hoc Classifier Routing (via Jev — [`bin/jev-route.py`](bin/jev-route.py)):**
   For open-ended requests outside a frozen study stage, call `jev-route "<request>"` (or `lab how "<request>"`). In one ~150–350 ms call to TypeSafe's Jev classifier (`jev-1.14.0`, 5 s timeout, deterministic local fallback if offline/unconfigured, automatic token-shape secret withholding), it returns:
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
   * **`mode = "homogeneous"` ($N=3$ identical blind runs $\to$ trace-level synthesizer):** used for single-objective, high-variance search or defect auditing (grounded in *Parallel Synthesis*, `arXiv:2606.14672v1` — passing full grounded tool outputs, never stripping evidence).
   * **`mode = "heterogeneous"` ($N=2\text{–}3$ distinct sub-roles):** used when functional or epistemic separation applies, enforcing blind commits before any bounded 1-round `comms` critique.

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
Register `~/.claude/hooks/agent-perms.py` as a `PreToolUse` hook matching `Bash|Agent|Task` in `~/.claude/settings.json`. It allows core roles to cross-delegate while blocking external-channel seats (`messenger`, `social-poster`, `crm`) and capping spawns (`SUBAGENT_MAX = 6`, `FINDER_MAX = 3`, `RECON_MAX = 3`).

### 3. Sync roles into Google Antigravity (`drake-roles` plugin)
```bash
cp bin/agy-roles-sync.py ~/.claude/bin/agy-roles-sync.py
python3 ~/.claude/bin/agy-roles-sync.py
```
This generates `~/.gemini/config/plugins/drake-roles/agents/*.md`, mapping Claude Code `Agent` grants directly to Antigravity's `[invoke_subagent, send_message, manage_subagents]`.

### 4. Enable the Jev ad-hoc router
```bash
cp bin/jev-route.py bin/jev-route ~/.claude/bin/
chmod +x ~/.claude/bin/jev-route.py ~/.claude/bin/jev-route

# Set TYPESAFE_API_KEY in ~/.secrets/models.env (mode 600) or export per command:
TYPESAFE_API_KEY=... python3 ~/.claude/bin/jev-route.py "Run 3 experimenters to audit this study spec"
```
Without `TYPESAFE_API_KEY` (or on >5 s timeout), `jev-route.py` returns a deterministic local fallback (`"source": "fallback"`) without failing.

### 5. Run the test suite
```bash
./ci.sh
```
