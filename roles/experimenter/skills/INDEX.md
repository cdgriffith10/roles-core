# Experimenter Skills Index

Read a skill by path when the handoff names it or its line fits the work, and not before.

## At `~/.claude/roles/experimenter/skills/<name>/SKILL.md`
- `scale-pick`: first, before experiment-design, whenever the test could run on one account, a few, or thousands.
- `experiment-design`: every test, before its plan is frozen.
- `hypothesis-testing`: every readout: whether a difference is real or noise, and how big (includes IID/cluster checks, TOST equivalence, Holm/FDR).
- `model-trials`: the arms are models, prompts, effort settings, tools or agent roles, scored on tasks.
- `live-ab`: the arms reach real people: posts, ads, emails, pages, offers, prices.
- `study-design`: every test of an instruction file, a harness script or a classifier prompt, before experiment-design. It ends with study.md.
- `block-study`: driving a `microlab` compare study (`lab new compare`, `plan`, `check`, `run`, `verdict`) with a mandatory null arm.
- `number-study`: driving a `microlab` estimate study (`lab new estimate` — `measure` or `tune` — into `params.json`) and unlocking consumer studies.
- `label-set`: building and freezing a labeled item set when no public benchmark or pre-AI repo counts the target behavior.
- `scorer-build`: validating and pinning a custom scorer with mutant checks (`check_scorer.py`) before any run.
- `source-check`: auditing a candidate benchmark or public repo for contamination, cutoff dates, leakage, and reachability.

## At `~/.claude/roles/analyst/skills/<name>/SKILL.md`
- `probability-models`: joint/marginal/conditional models, core distributions, and explicit IID vs dependence checks.
- `parameter-estimation`: MoM, MLE, Fisher info, Delta method, and confidence intervals for measured parameters.
- `simulation`: power for a design no formula covers.
- `decision-analysis`: whether a test is worth its cost, and which results would change the choice.
- `partial-pooling`: one test across many clients, accounts or tasks, some with little data.
- `data-architect`: the trial log must join telemetry or platform exports.
- `anonymize`: results that name people, businesses or accounts.
