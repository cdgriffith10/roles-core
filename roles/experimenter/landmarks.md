# Landmarks for harness experiments

Starting points for ideas, added 2026-11-24. Drake's models are closed, so the levers are the harness and the context around the model. Read a source before you build on it; the "found" column is one agent's reading on that date.

## Levers

Test a lever as a whole block, on or off, before any part of it.

- Instruction files, skills and role prompts. One sentence against the full file is a valid pair.
- Retrieval: a curated markdown vault, a code graph or an index, against plain grep and read.
- Allowed commands, tool count and tool descriptions.
- Lint, type-check and test feedback after each edit; hooks that block a write.
- State and history: compaction threshold, context cap, scratchpads.
- Memory across sessions.
- Structured output against free text.
- Decision gates: position (on the spec, on the output), count, and rewrite rounds.
- Planning or spec steps, subagent delegation, effort and thinking budget.

## Repos and benchmarks

| Landmark | Lever | Found |
|---|---|---|
| github.com/google-research/rrsi (arXiv 2609.24972) | Loop: noise band, tagged edits, leak check, token rule | Apache-2.0 |
| SHarP (arXiv 2610.04178) | Remove each module once, prune, confirm held-out | 24 of 27 modules pruned raised GAIA 29.4% to 35.0%; all 27 pruned gave 14.4% |
| github.com/dmmulroy/anti-slop | Lint feedback, TypeScript | 23 Oxlint rules, MIT, no hook, no measurement |
| github.com/cloudflare/oxlint-config | Lint and type-aware rules | 22 rules plus an inherited set, Apache-2.0 |
| github.com/Factory-AI/eslint-plugin | Lint rules as house conventions | 23 rules, unmaintained; take the ideas, write your own |
| github.com/SprocketLab/slop-code-bench (arXiv 2603.24755) | Code quality over repeated edits | 36 problems, MIT; erosion and verbosity scored by code against 473 human repos |
| SkillsBench (arXiv 2602.12670) | Skills | 87 tasks; compact skills +19 to +21.5 points, "comprehensive" +0.7 |
| arXiv 2609.20804 | Planning, tools, context tiers | Gains on weak models fade or reverse on strong ones |
| SWE-agent (arXiv 2405.15793) | Lint gate on edits | 18.0% with, 15.0% without, GPT-4 Turbo |
| pyrefly.org/blog/type-checking-agentic-workflows | Type checker in the loop | About 80% to 84% on well-typed code, no n given |
| MemDev-Bench (arXiv 2610.27524) | Memory | 35.3% to 42.6% on hard tasks |
| arXiv 2402.08115, 2310.01798 | LLM gates | Same-model gates rejected most correct answers in two domains |
| github.com/karpathy/autoresearch | Loop: one editable file, a fixed evaluator the agent cannot touch, a commit per trial, reset on no gain, a results ledger | MIT, dormant since 2026-03; accepts any gain on one run with no held-out split, so borrow the loop and keep our verdict rule |
| Mixture-of-Agents | Gate or judge built from several models | Not yet read; candidate arm for a gate |
| arXiv 2610.01471 | Reviewer panel: same vs cross model | 150 planted errors: one same plus one cross review caught 56.7% vs 42.7% for two same (+14.0, CI 6.7 to 22.0); vs two GPT reviews +4.1, CI -2.1 to 10.3; single cross no different from single same; capability confounded with model. HTML full text, finder 2026-11-30 |
| arXiv 2607.05904 | Reviewer sees the answer or solves first | Judge false-positive rate .719 with candidate visible, .012 when it commits to its own answer first; 3-judge ensemble still accepted 55% of wrong answers. Abstract only, 2026-11-30 |
| Zenodo 23678501 | Anchoring on a shown answer | 38.5% of blind dissenters endorsed once shown the answer as a colleague's. Abstract only, 2026-11-30 |
| arXiv 2608.16003 | Prior context in a reviewer | A prior audit episode in context lowered false alarms by 2.8 to 11.5 points (threshold shift). Abstract only, 2026-11-30 |
| arXiv 2512.02304 | Verifier family | Cross-family beat same-family beat self-verification over 37 models; effect sizes only in figures, not read. Text read, 2026-11-30 |
| arXiv 2508.13180 | Web-search contamination on keyed sets | About 3% of HLE, SimpleQA, GPQA keys found on Hugging Face; blocking cut accuracy about 15% on that subset. Abstract only, 2026-11-30 |
| BrowseComp-Verify | Tool-using verifier | Caught about 99% of wrong answers, accepted only about 20% of right ones. Finder summary, 2026-11-30 |

Longer notes: ~/Desktop/experiments/2026-11-24-line-test-redesign/research/. Reviewer-panel rows (2026-11-30): ~/Desktop/experiments/2026-11-30-reviewer-panel/plan.md section 16; no PDF converted with docdrop yet.

## Code quality

Score code quality by code, never by a model's opinion: SlopCodeBench's erosion and verbosity metrics, lint counts and clone counts, each beside the same metric on human code written before 2021-06-29. Use a benchmark's own reference solutions where it has them. (Drake, 2026-11-24: picks a corpus of clean human code plus benchmarks; the corpus is not built yet.)
