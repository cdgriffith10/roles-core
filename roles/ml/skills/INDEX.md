# ML Skills Index

Read a skill by path when the handoff names it or its line fits the work, and not before.

## At `~/.claude/roles/ml/skills/<name>/SKILL.md`
- `evaluation`: each run, before the first fit.
- `generalization`: loss-to-likelihood bridge, bias-variance and learning curves, distribution shift taxonomy (covariate/label/concept), and conformal prediction intervals for future cases.
- `tabular`: rows and columns with a target.
- `pretrained`: text, images or audio, or few labels: adapting a model someone else trained.
- `brainstorm` (`~/.claude/skills/brainstorm/`): no data, tool or project is named yet and Drake asks what to capture or which analyses or models could apply.

## At `~/.claude/roles/analyst/skills/<name>/SKILL.md`
- `probability-models`: joint/marginal/conditional distributions, Gaussian and core families, and IID vs dependence checks.
- `parameter-estimation`: MoM, MLE, Fisher information, Delta method, and confidence intervals for parameters.
- `forecasting`: the target is a series over time.
- `clustering`: groups among the rows, with no labels.
- `partial-pooling`: predictions for many groups, some with little data.
- `stochastic-models`: a system that moves between states.
- `unstructured-features`: free text, images, audio or video must become columns or labels.
