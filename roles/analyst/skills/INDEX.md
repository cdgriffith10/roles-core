# Analyst Skills Index

Read a skill at `~/.claude/roles/analyst/skills/<name>/SKILL.md` (or the explicit path noted) when the handoff names it or its line fits the work, and not before:

- `probability-models`: generative distributions (Gaussian/MVN, Binomial, Poisson, Exponential, Gamma, Beta), joint/marginal/conditional algebra, Bayes' rule, law of total variance, and IID vs dependence checks.
- `parameter-estimation`: estimating unknown parameters ($\mu, \sigma^2, p, \lambda$) via Method of Moments (MoM) and Maximum Likelihood (MLE), Fisher information/SEs, Delta method, likelihood-ratio tests, and confidence intervals.
- `brainstorm`: Drake brings data and wants ideas, the question is still open, or no data exists yet and Drake asks what to capture.
- `brainstorm` (`~/.claude/skills/brainstorm/`): no data, tool or project is named yet and Drake asks what to capture or which analyses or models could apply.
- `data-architect`: the data spans several files or sources, or how they join is unknown.
- `anonymize`: data that names people, businesses, accounts or places, before it leaves raw/, enters a dataset or reaches a model, or when Drake asks to anonymize.
- `regression`: how much one measure moves with others, or whether a trend is real. Sub-skills inside: `intervals`, `categories` (dummy variables), `curves-interactions`, `diagnostics`, `selection`, `time-series`.
- `hypothesis-testing` (`~/.claude/roles/experimenter/skills/`): whether a difference or effect is real.
- `causal-inference`: whether one thing caused another, when nobody assigned it at random. Sub-skills inside: `did` (difference-in-differences), `discontinuity`, `instruments`, `matching`, `synthetic` (synthetic control), `uplift` (who an offer moves).
- `partial-pooling`: estimates for many groups, where some groups have little data. Sub-skills inside: `empirical-bayes`, `multilevel`, `bayesian`, `ranking`.
- `linear-programming`: the best allocation of limited resources. Sub-skills inside: `sensitivity` (shadow prices), `integer`, `network` (transportation), `piecewise`.
- `matching`: pairing people or items, packing items into limited bins, or a schedule under many rules: assignment, bin packing, stable matching, constraint programming. Sub-skills inside: `assignment`, `packing`, `stable`, `scheduling`.
- `inventory`: how much to hold, order or commit ahead when demand is uncertain: stock, capacity, budget, queued work. Sub-skills inside: `newsvendor`, `eoq`, `safety-stock`, `lot-sizing`, `bullwhip`.
- `networks`: things joined by links: shortest path, flows, routing, where to locate, who is central in a graph. Sub-skills inside: `paths`, `flows`, `matching`, `routing`, `location`, `centrality`.
- `simulation`: a process with randomness that no formula covers. Sub-skills inside: `monte-carlo`, `discrete-event`, `inputs`, `arrivals`, `output-analysis`.
- `stochastic-models`: one queue's waits and capacity, or a system that moves between states. Sub-skills inside: `arrivals`, `queues`, `markov-chains`, `ctmc`.
- `process-flow`: work that enters, waits, gets worked and leaves across several steps: cycle time, bottlenecks, backlogs, batching, sequencing. Sub-skills inside: `littles-law`, `finite-buffers`, `batching`, `sequencing`.
- `survival`: time until an event, when some cases haven't had it yet. Sub-skills inside: `kaplan-meier`, `cox`, `parametric`, `competing` (competing risks).
- `clustering`: natural groups among the rows, with no labels given. Sub-skills inside: `partition` (k-means), `hierarchy`, `density`, `mixture`.
- `unstructured-features`: the answer sits in free text, images, audio or video, or in labels a person or model gave them. Sub-skills inside: `text-vectors`, `labeling`, `correction`, `media`.
- `decision-analysis`: a choice between options under uncertainty. Sub-skills inside: `trees`, `sensitivity`, `information` (value of information), `risk`, `criteria`, `curves`.
- `forecasting`: where a series goes next, and how sure that is. Sub-skills inside: `smoothing` (Holt-Winters), `arima`.
- `change-points`: whether a series shifted, and when. Sub-skills inside: `control-charts`, `spc` (chart setup, capability), `search`, `known-date`.
- `information-measures`: how diverse a set of items is, or how much one variable tells about another: Vendi Score, entropy, KL divergence, mutual information. Sub-skills inside: `entropy`, `divergence`, `dependence`, `vendi`.
