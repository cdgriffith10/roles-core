# Public benchmarks for reviewer, agent, instruction-file and classifier tests

Surveyed 2026-11-11 by a web subagent for Drake. Rows marked (checked) had their page reopened by the calling agent; the rest are the subagent's reading of the page named. Reopen a page before you quote its number in a plan. Drake's past PRs and the factory's history are not on this list, by Drake's ruling.

## Which benchmark for which test
- Reviewer or panel finding real defects in a diff: start with Qodo PR review. It holds injected defects with a clean original for each pair, across languages.
- Reviewer false alarms on Python: start with SWR-Bench. It has 500 clean PRs next to 500 change PRs, all from Python repos.
- Shell-script defects: start with the SaSh bug set. It holds 116 documented real bugs in 61 shell programs, each with a fixed version. It needs conversion to diffs.
- One agent setup against another on finishing tasks (panel, parallel synthesis, two builders that talk): start with Terminal-Bench 4.0 or 4.1. A verifier container grades pass or fail, with a published Opus 5.5 score of 66.4%.
- A test that needs room above the one-agent score: SWE-bench Pro (89.9%) and SWE-bench Multilingual (93.9%) are marked as having little room. Those are Opus 5.5 scores, so a Sonnet arm's headroom is unknown until you run a one-agent screen on the same tasks.
- A skill, role file or other instruction file: start with SkillsBench (section C). Each task runs with and without its skills, so it already has the paired form study-design asks for.
- A harness script or agent scaffold: start with Terminal-Bench 2.1, the 89-task set RRSI evolved on (section C).
- A classifier that must also decline (out-of-scope tickets, requests to refuse): start with CLINC150, which holds 1,000 out-of-scope test items (section D). No public set labels PR merge safety, so for Jev these are stand-ins.
- A change meant to keep code quality from eroding over many edits (an anti-slop prompt, a lint stack, a hook): start with SlopCodeBench (section E). It scores erosion and verbosity across checkpoints, which a pass-or-fail benchmark cannot see.
- A ticket or issue gate (approve, deny, ask for a rewrite): no public set labels good against bad tickets. Section F lists the tracker dumps and hand-labelled sets a label-set study can be built from, and when each applies.
- A public online repo written before AI coding tools (work dated before 2021-06-29): a source of tasks and labels beside these benchmarks. Our own repos are all AI-era and do not count (Drake, 2026-11-27). Section G lists repos and how to pull merged PRs; skills study-design and label-set give the mining steps and the date check.
- A test of whether a result depends on an instruction's exact wording: this is a design, not a benchmark. Read ~/.claude/roles/experimenter/test-designs.md.
- A test with no fit on this list: tell Drake. Do not fall back to Drake's PRs or the factory's history.

## Why not our own work (evidence)
Drake, 2026-11-11: "Three agents have told me that working with our work and setting experiments on that does not work."
- A two-builder pilot built 13 task packages from software-factory history on 2026-11-11. 5 were big enough to use (over 100 code lines), and two of those share one hidden test file.
- One Sonnet builder alone passed 46 of 46 hidden tests that an Opus audit judged derivable from the spec, and 2 of 61 tests added by later fix commits. The audit judged 1 of those 61 derivable from the spec, and 17 contradict it. The tasks sat at the ceiling where the test was fair and at the floor where it was not, so they could not show a gain. Cost $2.14.
- The other two agents' reports are not in this file's author's hands. Drake reports that three agents reached the same conclusion.

## A. Does a reviewer find real defects in a diff, and does it raise false ones?

| Benchmark | Size | Python / shell | Gold labels | Clean examples | Main weakness |
|---|---|---|---|---|---|
| Qodo PR review (held: 100 PRs, 8 repos) | 100 PRs, 580 issue rows | 15% of functional rows .py / 0 | Injected defects | The original arm of each pair | Injected; no severity; median diff 208 lines |
| SWR-Bench, arxiv.org/abs/2509.01494 (checked) | 1,000 PRs | 12 Python repos from SWE-bench / 0 | Gemini extraction agreed over 3 runs, then two human annotators per PR | 500 clean, 500 change | Dataset link not found; SWE-bench repos sit in training data |
| SWE-PRBench, arxiv 2603.26130 | 350 PRs, 65 repos | 69.1% / 0 | Real human review comments | None | A missed human comment may not be a defect |
| CodeFuse-CR-Bench (SWE-CARE), arxiv 2509.14856 | 601 PRs, 70 repos | 100% / 0 | Mined reviews, filtered by two authors | None | Scores review quality, not defect hits |
| c-CRAB, arxiv 2603.23448 | 184 PRs, 234 comments | Not stated | Human comments turned into tests | None | 82% of tests check structure |
| CR-Bench (Nutanix), arxiv 2603.11078 | 584, 174 verified | Python repos | Built by a model from SWE-bench issues | None | No repo link found |
| Martian Code Review Bench, github.com/withmartian/code-review-benchmark | 50 PRs, 5 repos | One Python repo / 0 | Human golden comments | None | Small; MIT |
| Greptile, greptile.com/benchmarks | 50 bugs, same 5 repos | 10 of 50 / 0 | Bug-fix PRs traced to the commit that added the bug | None | Ignores false alarms |
| GitHub ReviewBench, github.blog | 219 PRs, 19 languages | Shares not stated | Humans, models and static tools | None | Built by a vendor |
| SaSh bug set, github.com/atlas-brown/sash (checked: the repo has a `benchmarks` folder; contents not opened) | 116 bugs in 61 shell programs, per the SOSP 2026 paper | 0 / 100% | Documented real bugs with fixed versions | The fixed versions | Built for a static analyser; needs conversion to diffs; MIT |

Wrong fit, listed so nobody proposes them again: Defects4J (Java), PrimeVul (C and C++, function level), CodeReviewer (2022, hunk level), NL2Bash and InterCode-Bash (they score command writing, not defect finding).

Best fit today: Qodo for a first read across languages, SWR-Bench for Python false alarms, the SaSh set for shell.

## B. Does an agent setup (one agent, a panel, parallel synthesis) finish more tasks?

| Benchmark | Size | Grading | Anthropic's Opus 5.5 score | Note |
|---|---|---|---|---|
| Terminal-Bench 4.0 and 4.1, tbench.ai (checked) | 66 tasks per Anthropic's system card | A verifier container grades pass or fail | 66.4%, SE 2.6 points, xhigh effort, Claude Code harness, 5 trials per task (anthropic.com/news/claude-opus-5-5) | Task completion only, no review. Tasks include Bach-style music, 3D models and a database cutover, so it is not a shell-script set. Run with Harbor. The 35 leaderboard runs on 4.0 cost 116k USD in total. All 35 stayed inside their 95% intervals when regraded on 4.1. |
| Terminal-Bench-Science 0.1 (checked) | 70 | Hidden tests | 58.7%, SE 3.5 to 5 points | Science tasks |
| SWE-bench Pro, github.com/scaleapi/SWE-bench_Pro-os | 731 public | Tests | 89.9% per the system card; split and scaffold not stated | Little room above 90% |
| SWE-bench Multilingual | 300, nine languages | Tests | 93.9% per the system card | Little room |
| SWE-bench Verified | 500 | Tests | None published for Opus 5.5 | |
| SWE-Lancer | 1,400+ | End-to-end tests | None | Repo archived July 2025 |
| SWE-rebench, arxiv.org/abs/2505.20411, huggingface.co/datasets/nebius/SWE-rebench, swe-rebench.com (checked 2026-12-01) | Dataset: 21,336 Python task instances from 3,468 repos. Benchmark in the paper: 294 tasks from 169 repos. Leaderboard window 15/05/2026 to 01/07/2026: 111 problems from 65 repos. Nebius authors; arXiv 2025-05-26, revised 2025-11-04 | A task is a merged PR linked to a resolved issue, with a base commit, a solution patch and a test patch. It counts as solved when the PR's failing tests pass and its passing tests keep passing. Reported as resolved rate with SEM and pass@5; the paper runs each model 5 times | Not confirmed | Here because it supplies fresh tickets with held-back tests for the route gate experiment. Refreshed over time: yes, the paper and leaderboard describe continuous collection; the news list shows irregular updates (2026-03-20 to 2026-06-09), no fixed schedule. Whether the agent cannot see the tests: not confirmed. Dataset licence cc-by-4.0, each repo's licence in `license_name`. The page does not define the leaderboard's Resolved Rate or its decontamination label |
| CooperBench, arxiv.org/abs/2601.13295, github.com/cooperbench/CooperBench, huggingface.co/datasets/CodeConflict/cooperbench-dataset, cooperbench.com (checked 2026-12-01) | 652 tasks per the paper body, the site and PyPI (the abstract says over 600); 12 libraries, 4 languages. Stanford and SAP Labs authors; arXiv 2026-01-19, revised 2026-01-26 | A task is a repo state plus two features, each with its own unit tests. Each of two agents gets one feature. The patches are merged with `git merge-file`; the task passes only if the merge is clean and both features' tests pass on the merged code | Not confirmed | Here because it supplies tasks where several agents edit one codebase, for the many-tickets stage of the route gate experiment. Paper v2: GPT-5 and Claude Sonnet 4.5 reach about 25% in two-agent mode, about half their one-agent rate. Tests and gold patches are withheld from agents. Refreshed over time: not confirmed, neither paper nor site says. Dataset licence: not confirmed; PyPI lists the package as MIT, the paper as CC BY-SA 4.0, the site states none. The pairs are two agents, not a larger team |

Using a published score as the one-agent baseline:
- Match its setup (harness, effort, trials, timeout, benchmark version) or the comparison measures the setup.
- The published number carries its own noise. At SE 2.6, a gain under about 5 points sits inside it; with the same noise on your arm, under about 7 (1.96 x 2.6 x sqrt 2).
- A published score gives one number, so the comparison is unpaired. Your own one-agent run on the same tasks allows a paired test, which detects a smaller gain.

Published parallel results, all pick-one and none a synthesis: Trae on SWE-bench Verified, 5 parallel attempts with a selector, 68.2% against 60.6 to 62.8% single (se-research.bytedance.com); CodeMonkeys, arxiv 2501.14723. No synthesis result on Terminal-Bench was found.

## C. Does an instruction file, skill or harness change move an agent's results?

Surveyed 2026-11-24 by web subagents for Drake. (checked) means the calling agent searched the saved paper text for the numbers.

| Benchmark | Size | Grading | Published reference | Note |
|---|---|---|---|---|
| SkillsBench, arxiv 2602.12670, github.com/benchflow-ai/skillsbench (checked against the current arXiv HTML) | 87 tasks, 8 domains; the first version said 86 tasks, 11 domains | Deterministic verifiers; pass rate averaged over 3 trials per task | Curated skills lift the mean pass rate from 33.9% to 50.5% over 18 model and harness pairs; per pair the lift runs from +4.1 to +25.7 points. Claude Code + Opus 4.7 reaches 61.2% with skills | Paired with-skills and no-skills arms. Self-written skills scored 8.1 to 11.5 points below no skills. Subagent read the repo licence as Apache-2.0 |
| Terminal-Bench 2.1 (checked in the RRSI paper) | 89 tasks | Verifier container, pass or fail | RRSI moved Opus 4.8 from 74.2 to 80.2 with a measured noise band of 0.017 | Runs on Harbor. RRSI used 1.56M to 2.42M tokens per trial |
| GAIA, as SHarP used it (arxiv 2610.04178, checked) | 50 dev tasks plus a held-out set | Answer match | OpenHands on Qwen3.5-122B: 29.44% with the full harness, 35.00% with 24 of 27 modules pruned, 14.44% with all 27 pruned | Needs web access, so runs drift with the live web |
| AGENTS.md study, arxiv 2602.11988 (checked) | SWE-bench tasks plus repos that ship a context file | Tests | Context files moved the resolve rate 0.5 to 2.4 points, not significant, and raised cost 20 to 23% | Evidence that SWE-bench style tasks may not see an instruction file. Run the visibility gate first |

The same change moves different models by different amounts. On SkillsBench inside one harness (OpenHands), skills added 8.4 points for Opus 4.8 and 25.7 for GLM 5.1. All 18 pairs moved the same direction. Run the verdict on the model the file will ship to.

## D. Does a classifier prompt route right, and decline what it should?

Surveyed 2026-11-24 by a web subagent; none of these pages was reopened by the calling agent.

| Benchmark | Size | Labels | Items where the right answer is to decline | Licence | Weakness |
|---|---|---|---|---|---|
| CLINC150, github.com/clinc/oos-eval, HF clinc/clinc_oos | 150 intents; 100 train, 20 validation, 30 test per intent | Human-written queries | 1,000 out-of-scope test items | cc-by-3.0 | Short one-line queries from 2019; likely in training data |
| Banking77, HF PolyAI/banking77 | 13,083 queries (10,003 train, 3,080 test), 77 intents | Human | None | CC BY 4.0 | One domain; no decline class |
| NLBSE'24 issue reports, github.com/nlbse2024/issue-report-classification | About 3,000 GitHub issues from 5 repos; bug, feature or question | Repo labels | None | Not read | Three classes; repo archived 2025-11-24. Published: GPT-4o 65.47% F1 without tuning (arxiv 2506.00128) |
| Tobi-Bueck/customer-support-tickets (HF) | 61.8k tickets, English and German | Synthetic | None | cc-by-nc-4.0 | Generated by a model; non-commercial |

No real IT-ticket set with a permissive licence was found on 2026-11-24.

## E. Does a change stop code quality eroding over a long task?

Read 2026-11-24 through a page summariser by a web subagent; no number here was reopened by the calling agent.

| Benchmark | Size | Scoring | Published result | Weakness |
|---|---|---|---|---|
| SlopCodeBench, arxiv 2603.24755, github.com/SprocketLab/slop-code-bench (MIT), problems in github.com/gabeorlanski/scb-problems, scbench.ai | v2: 36 problems, 196 checkpoints, 15 models; v1 had 20 problems, 93 checkpoints | Tests per checkpoint, plus erosion (share of complexity mass in functions with cyclomatic complexity over 10) and verbosity (flagged and cloned lines over all lines; the paper says 137 AST-grep rules) | Ships four prompts to compare: just-solve, anti_slop, plan_first, plan-and-test | Python only. A fresh container per checkpoint, 2-hour wall limit, no turn or cost cap, so set a spend cap yourself. The rule list was not found on the pages read. The anti-slop arm is prose only, with no linter in the loop |

When it applies: the block under test acts on how code is written (prompt, lint rules, a hook, a review gate) and the claim is about quality over many edits. When it does not: a claim about finishing a task; use section C.

## F. Is a ticket good enough to build from?

Surveyed 2026-11-25 by a web subagent. "Opened" means the page or paper was fetched once; nothing was downloaded or read twice. Full table with sizes and problems: ~/Desktop/experiments/2026-11-24-line-test-redesign/research/public-issue-sets.md.

No public set is a ready good-against-bad ticket benchmark. A tracker's Resolution field (INVALID, WONTFIX, DUPLICATE against FIXED) records what a maintainer did, which is not the same as "an agent could build from this", so labels must be derived and then audited by the label-set skill.

| Source | Size | Outcome field | When it applies | Weakness |
|---|---|---|---|---|
| Public Jira Dataset, zenodo 10.5281/zenodo.5882881 v7 (opened) | 16 Jira sites, 1,822 projects, 2.7M issues | resolution name and date; changelog rebuilds the first-filed text | Largest pre-2021 pool for derived labels; CC BY 4.0 | 5.8 GB MongoDB dump; resolution values differ by project |
| Mozilla and Eclipse defect set, github.com/ansymo/msr2013-bug_dataset (opened) | over 200,000 reports | status and full history in XML | Pre-2013 reports with first-filed values | Licence not stated; the Hugging Face copy keeps FIXED only |
| BugHub, github.com/logpai/bughub (opened) | 7,019 to 205,069 per project | duplicate only | A duplicate-detection arm | No invalid or vague label |
| Herzig, Just, Zeller 2013 (page opened, number from a snippet) | over 7,000 hand-examined reports, 5 projects | manual type; 33.8% of filed bugs were not bugs | A small hand-labelled check on derived labels | Columns undocumented |
| SWE-bench Verified annotations (announcement opened) | 1,699 annotated, 500 kept; 38.3% flagged underspecified | underspecified flag | Tickets with tests, so "bad" can mean "the build fails" | Every item has a merged fix; files not located |
| Ambig-SWE, arxiv 2502.13069 (opened) | 500 issues in full and underspecified forms | agent resolve rate per form | The only set that rewrites a ticket and judges again | Rewrites are machine-made |

Fails the 2021-06-29 date rule: IssueLighter (arxiv 2611.02721), BRQGen, most of GitBugs, Brave labels after 2021. Not usable: NLBSE (type labels), BugsRepo (FIXED only).

## G. Public repos from before AI coding tools

Drake, 2026-11-27: online repos only, and PRs "must have been merged". Use issues, tickets and PRs from public GitHub repos dated before 2021-06-29. The date does not apply to a published benchmark, which may hold later work (Drake, 2026-12-01).

Facts already pulled for these repos sit in `~/.claude/roles/experimenter/repo-bin/` (index: `INDEX.md`). The experimenter cannot open it: ask a recon subagent with model "sonnet" (up to 3 per run), and it returns options with figures and file paths.

How to pull: GitHub still serves the history. `gh api repos/<owner>/<repo>/pulls/<n>` gives merged, merged_at, additions, deletions, changed_files, commits, base and head; search `repo:<r> is:pr is:merged merged:<2021-06-29` lists them. GH Archive (gharchive.org) holds every public event from 2011-02-12 for bulk pulls. The Wayback Machine is not a route: it holds 19 of React's PR pages for 2015 to 2017 (checked 2026-11-27).

Counts before 2021-06-29, from GitHub search on 2026-11-27 (merged / closed unmerged):

| Repo | Language | Merged | Closed unmerged |
|---|---|---|---|
| rails/rails | Ruby | 18,318 | 8,897 |
| kubernetes/kubernetes | Go | 48,099 | 15,072 |
| rust-lang/rust | Rust | 34,714 | 11,172 |
| rust-lang/cargo | Rust | 3,734 | 662 |
| elastic/elasticsearch | Java | 39,887 | 6,791 |
| ansible/ansible | Python | 33,441 | 11,224 |
| pandas-dev/pandas | Python | 16,185 | 4,842 |
| scikit-learn/scikit-learn | Python | 7,509 | 3,308 |
| matplotlib/matplotlib | Python | 10,801 | 1,696 |
| sympy/sympy | Python | 7,100 | 2,805 |
| astropy/astropy | Python | 5,868 | 1,125 |
| pytest-dev/pytest | Python | 3,438 | 591 |
| psf/requests | Python | 1,360 | 711 |
| pallets/flask | Python | 1,214 | 715 |
| django/django | Python | 6,597 | 7,683 |
| tensorflow/tensorflow | C++, Python | 12,689 | 5,204 |
| symfony/symfony | PHP | 16,560 | 8,723 |
| laravel/framework | PHP | 10,695 | 10,305 |
| moby/moby | Go | 16,709 | 4,353 |
| microsoft/vscode | TypeScript | 7,057 | 2,399 |
| vuejs/vue | JavaScript | 1,033 | 770 |

- Strongest sources (Drake, 2026-11-27): rails/rails, kubernetes/kubernetes, rust-lang/rust, pandas-dev/pandas, microsoft/vscode. Start there.
- Subagents may do the pulling. Give each a list of repos and REST reads only: `gh api -X GET search/issues -f q='repo:<r> is:pr is:merged merged:2016-01-01..2016-03-31' -f per_page=25` for lists and counts (`--jq .total_count`), and `gh api repos/<owner>/<repo>/pulls/<n>` for one PR's merged flag, dates, size and base and head branches. A hook bars subagents from `gh api graphql`, and a guard blocks shell loops around gh. Search allows 30 calls a minute per token, shared by every agent.
- Check the merged flag per year, never per repo. Yearly search counts on 2026-11-27 (merged / closed unmerged): pandas 2016 shows 329 / 948, a merged share of 26%, against 84%, 81% and 86% in 2014, 2018 and 2020; cause unchecked, so skip pandas 2016 or detect merges from commits. django 2014 shows 304 / 1,449. Merged share also moves with maintainer policy: laravel/framework 45% to 56% across 2014 to 2020, psf/requests 67% (2014) down to 46% (2020), symfony 47% (2014) up to 76% (2020).
- Default branches of symfony/symfony (8.3) and laravel/framework (13.x) are version branches, so read each PR's base branch before treating "merged" as "landed on the main line".
- microsoft/vscode opens 11.5 to 16.7 issues per PR (2016 to 2020), where most repos here sit near 1: its issues are plentiful, its PRs are few.
- A guard caps this Mac at 300 gh calls an hour across all agents. Four agents pulling at once spent it before any per-PR sample ran. Plan pulls as calls per hour: 21 repos with 40 single-PR reads each is over 1,000 calls.
- Merged flag unreliable, because maintainers land commits outside GitHub's merge button: nodejs/node (13% flagged merged), angular/angular (16%), Homebrew/homebrew-core (15%), golang/go (0, reviews run on Gerrit). Skip them or detect merges from commits.
- django keeps tickets on Trac, so its GitHub issue count is 0. facebook/react serves single PRs but returned 0 to search with our token; unexplained.
- A closed-unmerged PR is not proof of a bad PR: duplicates, superseded work and stale closes sit in that pile.
- Ready-made sets: Zhang et al. `new_pullreq` (Zenodo 10.5281/zenodo.4837135; 3,347,937 PRs, 11,230 projects, to 2019-06-01, CC BY 4.0, 95 features, no PR text); pullreqs by Gousios and Zaidman (github.com/gousiosg/pullreqs, BSD-2, field `merged_using`); CROP (Zenodo 3599150, Gerrit reviews with discussion, CC BY 4.0). None downloaded yet. ghtorrent.org did not load.
- Public models may have trained on these repos. Print the date beside the model's cutoff (source-check 9) and check for the answer inside the container (source-check 6).

## Not confirmed on 2026-11-11
- Terminal-Bench's 8-hour agent timeout and GPU tasks (subagent's reading of tbench.ai).
- Licences marked "not stated" by their pages; BugsInPy's size.
- Sphinx, SecBench, Augment and CodeRabbit benchmarks, and a ShellCheck-labelled corpus: not opened.


## Moved from the reviewer's benchmarks file (2026-11-27)

From roles/reviewer/benchmarks.md, which is now archived/roles/reviewer/benchmarks.md. Text copied as it stood.

### Why past PRs are a biased benchmark

Session 9bb2b792 (2026-11-11) audited the reviewer benchmark built from our own PR history. One reader judged 80 of 112 gold defect spans not a defect (22 real, 9 doc-only, 1 not visible), and 10 of 29 defect tasks held no defect. 22 of 29 defect tasks took their gold from a later review edit, so they score agreement with an earlier reviewer, not defect finding. Drake's rule that day: "we gotta use QoDo, or some live benchmark." In-house history serves only as a direction check. The proposed lesson note is in the vault: Capture/Lessons/Lesson 2026-11-11 Test on outside benchmarks, not our own history.md (status proposed).

### Qodo PR-Review-Bench (the standard)

- URL: https://huggingface.co/datasets/Qodo/PR-Review-Bench (page read 2026-11-21). Method write-up: https://qodo.ai/blog/how-we-built-a-real-world-benchmark-for-ai-code-review (URL seen in session 3533eb39 search results, not opened).
- Measures: defect finding. Defects were injected into merged PRs: best-practice violations, and functional bugs such as edge cases, race conditions and resource leaks. Score precision, recall and F1 against the ground-truth issues.
- Size: 100 PRs, 580 injected issues (309 functional, 271 rule violations, per session 3533eb39). Languages: TypeScript, Python, JavaScript, C, C#, Rust, Swift. Licence: MIT.
- Run: each PR sits in the GitHub org agentic-review-benchmarks (`pr_url_to_review` in the JSONL). Run the reviewer on each PR, then match its findings to the `issues` (file, line span, snippet, rule name). The page gives no download commands.
- Cost: the page states none. Local figures: about $1.80 per review (session 5b2e7aad, Studio pilot); about $0.327 per cell at the line-test reviewer price, so 6,000 cells would be about $1,960 (session 3533eb39); $0.76 a cell for the remaining cells (ledger t-86e945).
- Limit: all 100 PRs carry defects and none is clean, so it cannot price a false alarm or place an approve/block line. Block-everything scores 100 of 100. Add clean PRs or use SWR-Bench for false alarms.
- Pilot already run: Qodo PR-Review-Bench prefect #8, twice (clean version and planted version with 4 labelled issues), in ~/AgentTmp/review-bench on the Mac Studio (not on this MacBook), 2026-11-15, $3.58. The planted version was held with two P1 findings and caught 3 of 4 issues at the exact line; the clean version was approved. The Fable synthesizer failed on both runs, cause unknown. The full set of 24 reviews then ran on 2026-11-19 (runs.jsonl there: 24 done, 4 failed starts; 13 labelled flag, 11 clear; run.log total $45.36). Log: Daily Log 2026-11-16, "Offline review pilot finished on the Mac Studio". The 100-PR JSONL copy from session 3533eb39 sat in a scratchpad that no longer exists.

### Other public benchmarks (rows with facts not above)

All rows come from the research table in session 3533eb39, not checked on the benchmark's own page. URLs not listed were not found.

| Name | URL | Measures | Size | Run and cost |
|---|---|---|---|---|
| Martian Code Review Bench | github.com/withmartian/code-review-benchmark | Golden human comments, LLM-judged precision | 50 PRs, 5 repos (Sentry), MIT | unconfirmed |
| SaSh bug set | unconfirmed (paper: atlas-group.cs.brown.edu/pdf/sash:sosp:2026.pdf) | Shell bugs with fixed versions | 116 bugs, 61 shell programs | unconfirmed whether the repo ships the set |
