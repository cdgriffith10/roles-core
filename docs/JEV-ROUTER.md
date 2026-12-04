# Jev Role, Sub-Role & Team Router (`jev-route`)

Lightweight ad-hoc router backed by TypeSafe's Jev classifier (`https://api.typesafe.ai/v1/systemone`, `jev-1.14.0`). It keeps the full role/sub-role catalog out of the calling agent's context window and returns strict JSON in ~150–350 ms.

## Two-Tier Routing Architecture
1. **Deterministic (`microlab` stages):** Run `lab next <study> --json` (or `lab card <study>`). `microlab` derives the exact stage, tag (`auto | owner | role`), `role`, `subroles[]`, `mode`, `n`, `comms_protocol`, and `spec_open_first` directly from the hashed files on disk (`study.toml`, `needs.json`, `check.json`, `env-review.json`, `versions.json`, `run.json`).
2. **Ad-hoc (`jev-route` / `lab how`):** When a prompt does not belong to a frozen `microlab` study stage and needs role/sub-role or team-composition selection (`single` vs. `homogeneous` Parallel Synthesis vs. `heterogeneous` epistemic split), run:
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
  "role": "analyst",
  "subroles": ["analyst-objective", "analyst-measure", "analyst-fit-check"],
  "mode": "heterogeneous",
  "n": 3,
  "comms_protocol": "blind-commit-then-1-round-comms",
  "reason": ""
}
```
* `mode = "single"` (`n = 1`): `comms_protocol = "direct"`.
* `mode = "homogeneous"` (`n > 1`): $N$ independent blind runs of the same role $\to$ trace-level synthesizer (`comms_protocol = "blind-parallel-then-synthesize"`).
* `mode = "heterogeneous"` (`n > 1`): $N$ distinct epistemic/functional sub-roles (`comms_protocol = "blind-commit-then-1-round-comms"`).

## Security & Fail-Safe Behavior
* Credentials stay inside `~/.secrets/models.env` (`TYPESAFE_API_KEY`) and are injected per-call by `~/.claude/bin/withkeys models -- ...` inside `~/.claude/bin/jev-route`. Keys are never exported globally or printed.
* Outbound requests are scanned for token shapes (`sk-...`, `ghp_...`, `AKIA...`, etc.); any hit withholds the network call (`reason: "secret_withheld"`).
* Timeout defaults to 5 s (per `microlab` SPEC Section 7). Missing keys, timeouts, or non-200 HTTP responses return a deterministic local fallback (`source: "fallback"`) without blocking the agent.

## Tests
```bash
python3 ~/.claude/bin/test_jev_route.py -v
```
