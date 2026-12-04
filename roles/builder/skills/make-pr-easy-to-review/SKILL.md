---
name: make-pr-easy-to-review
description: Prepare PRs for review by cleaning noisy history, improving PR descriptions, and adding reviewer guidance without changing code behavior. Use for "make this easy to review", "tidy this PR", "clean up commits", or "annotate the diff". Runs after deslop on every branch an agent built; in a wave, guidance mode only.
disable-model-invocation: true
---

# Make PR Easy to Review

Prepare a PR so a reviewer can quickly understand the intent, important files, and risk. The default goal is reviewability without behavior changes.

## Workflow

1. Resolve the target PR from the user-provided URL or current branch.
2. Inspect commits, diff size, changed paths, generated files, and PR description.
3. Identify reviewability issues: noisy commits, stale description, unrelated changes, mixed mechanical and logic changes, missing tests, or unclear reviewer entry points.
4. Propose a plan before rewriting history or force-pushing.
5. Apply safe improvements, then verify the tree or diff still matches the intended code.

## History Cleanup

Only rewrite history when the user asks for it or agrees to the plan. Before rewriting:

```bash
gh pr view <PR> --json title,headRefName,baseRefName,state,commits
git fetch origin <headRefName> <baseRefName>
ORIGINAL_TREE=$(git rev-parse origin/<headRefName>^{tree})
```

Good commit groupings usually follow dependency order:

1. Schema/storage or generated API definitions.
2. Core logic.
3. Wiring and integration.
4. UI or surface behavior.
5. Tests.

After rewriting, verify content identity:

```bash
echo "Original tree: $ORIGINAL_TREE"
echo "Current tree:  $(git rev-parse HEAD^{tree})"
git diff origin/<headRefName> --stat
```

Do not push if the tree changed unintentionally.

## Reviewer Guidance

When code behavior should stay untouched, prefer PR description and review notes:

- Add a TL;DR that matches the actual diff.
- Separate core files from generated or mechanical files.
- Call out risky behavior changes, migration order, rollout plan, and test coverage.
- Link issue trackers, dashboards, or design docs when they explain intent.

## Wave mode

No human is present in a wave, so step 4 and History Cleanup do not run. The worker applies Reviewer Guidance only (a TL;DR that matches the diff, core versus mechanical files, risk and rollout, links), then hands the slice to the verify seat. A history rewrite or a force-push inside a wave is a defect the verify seat REFUTES.

## Guardrails

- Never hide meaningful behavior changes inside "cleanup".
- Never bypass hooks or add suppression comments (Option 1: stop and report in hand-back if a rule and ticket conflict).
- If the PR is too large to make reviewable with notes, recommend splitting instead of polishing around the problem.

Port of pstack-Codex 273d217 (cursor-team-kit lineage), adapted for Option 1 zero suppressions. History rewrites and force-pushes wait for Drake's typed line, per AGENTS.md. Invoked explicitly by `ticket/SKILL.md` step 9.
