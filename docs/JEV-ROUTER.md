# Jev Role, Sub-Role & Team Router (`jev-route`)

Lightweight ad-hoc router backed by TypeSafe's Jev classifier (`https://api.typesafe.ai/v1/systemone`, `jev-1.14.0`). It keeps the full role/sub-role catalog out of the calling agent's context window and returns strict JSON in ~150–350 ms.

## Two-Tier Routing Architecture
Inside any `microlab` study folder, deterministic `lab next <study> --json` is authoritative and never replaced by Jev; use `jev-route` / `lab how` only for ad-hoc requests outside a frozen study stage.

1. **Deterministic (`microlab` stages):** Run `lab next <study> --json` (or `lab card <study>`). `microlab` derives the exact stage, tag (`auto | owner | role`), `role`, `subroles[]`, `mode`, `n`, `comms_protocol`, and `spec_open_first` directly from the hashed files on disk (`study.toml`, `needs.json`, `check.json`, `env-review.json`, `versions.json`, `run.json`).
2. **Ad-hoc (`jev-route` / `lab how`):** Single unified Jev CLI router (`roles-core/bin/jev-route.py`) for open-ended requests outside a frozen study stage — deciding single specialist, same-subtype `homogeneous` Parallel Synthesis, or distinct-subtype `heterogeneous` splits:
   ```bash
   ~/.claude/bin/jev-route "<plain-English request>" [--n 3]
   # or inside microlab:
   lab how "<plain-English request>"
   ```

## Output Schema
```json
{
  "source": "jev",
  "model": "jev-1.14.0",
  "latency_ms": 180,
  "role": "builder",
  "subroles": ["builder-model", "builder-core", "builder-edge", "builder-verify"],
  "overlays": ["builder-rust"],
  "mode": "heterogeneous",
  "n": 4,
  "comms_protocol": "blind-commit-then-1-round-comms",
  "reason": ""
}
```
* `mode = "single"` (`n = 1`): `comms_protocol = "direct"`.
* `mode = "homogeneous"` (`n > 1`): $N$ identical blind runs of one role or one same subtype (e.g., `3x analyst-measure` or `3x experimenter`) $\to$ trace-level synthesizer (`comms_protocol = "blind-parallel-then-synthesize"`).
* `mode = "heterogeneous"` (`n = 2..5`): $N$ distinct epistemic/functional sub-roles (e.g., `analyst-{objective,measure,fit-check}`, Set B+ `builder-{model,core,edge,verify}`, or PR-adaptive `reviewer-{model,core,edge,verify,spec}`, with any Tier 2 language overlays in `"overlays"` so they never evict a seat; `comms_protocol = "blind-commit-then-1-round-comms"` for build/research panels and `"blind-commit-then-evidence-gated-union"` for reviewer panels).

## Security & Fail-Safe Behavior
* Credentials stay inside `~/.secrets/models.env` (`TYPESAFE_API_KEY`) and are injected per-call by `~/.claude/bin/withkeys models -- ...` inside `~/.claude/bin/jev-route`. Keys are never exported globally or printed.
* Outbound requests are scanned for token shapes (`sk-...`, `ghp_...`, `AKIA...`, etc.); any hit withholds the network call (`reason: "secret_withheld"`).
* Timeout defaults to 5 s (per `microlab` SPEC Section 7). Missing keys, timeouts, or non-200 HTTP responses return a deterministic local fallback (`source: "fallback"`) without blocking the agent.

## Tests
```bash
python3 bin/test_jev_route.py -v
```
