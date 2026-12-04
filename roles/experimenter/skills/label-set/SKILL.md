---
name: label-set
description: Build the labelled items for a classifier, gate or reviewer test when no public benchmark holds the right answers and no pre-AI human repo can stand in as the reference.
---

Read ~/.claude/roles/experimenter/skills/scorer-build/SKILL.md first; its checker gates the finished set. Use this skill only after benchmarks.md and one web search each by two subagents turn up no public set that counts the behavior. Write the search terms and what they returned into labels.md, since a search that finds nothing proves little.

A label set built by the model under test, or from Drake's own tickets and PRs, measures agreement with ourselves. Each step below exists to keep that out.

1. Write the label guide before any arm produces output: the classes, the one question a labeler answers per item, and two worked items per class. Include the class where the right answer is "do nothing" (a sound ticket, a clean PR). Hash the guide into labels.md.
2. Take items from public sources, never from Drake's repos or the factory's history: public issue trackers, public PRs, public support and intent sets. Prefer items written before 2021-06-29, so that people wrote them. Record the source, the query and the snapshot date.
3. Label by the strongest source the item allows, in this order, and record which one each item used.
   a. Built truth. Take a sound public item and plant one known fault in it (remove the acceptance test, add a contradiction, widen the scope, drop the file it names). The fault is the label. Keep the untouched item as the paired "do nothing" row. A script plants faults from a list fixed in the guide; when a model writes the faulted text, a second pass checks that the fault is present and that nothing else changed.
   b. Recorded outcome. Use what later happened to the item in public: an issue closed as duplicate, invalid or needs-info; a PR merged unchanged against one reverted or reworked. Write the mapping from outcome to label in the guide first. Outcomes carry their own bias (a maintainer's mood, a stale bot), so audit 30 rows by reading them.
   c. Panel. Two or more labeler models from different families, none of them the model under test or its vendor's sibling where another family is on hand, vote from the guide alone. They see the item and never an arm's answer. A unanimous vote sets the label. A split row leaves the gates and stays in the file marked split.
4. Report the share of rows that split, by class. Dropping splits removes the hard items, so a gate's score on the remainder is an upper bound; say so in the readout.
5. Check the labels before any gate sees them. Plant 30 items with a known answer among the panel's rows and require the panel to get 29 or more right. Have a subagent that never saw the guide's worked items relabel a random 50 and report agreement as Cohen's kappa. Below 0.6, rewrite the guide and relabel; do not patch single rows.
6. Fix the class mix from a pilot of real traffic or a public rate, and write it as class weights. A set that is half faults overstates a gate that blocks often.
7. Size by the rate you must read. A rate known to within 5 points either way at 95% needs about 385 rows of that class; to within 10 points, about 97. A set of 1,000 split evenly reads both error rates to within about 4.4 points.
8. Split before the first run: dev for writing prompts, held-out read once for the verdict, stratified by source. The person or agent who writes the gate's prompt never sees held-out rows and never writes labels.
9. Freeze: one items.jsonl, one labels.jsonl, the guide, and a sha256 of each in labels.md. A changed label after results exist is an amendment under scorer-build line 10, with both scores reported.
10. Write the error costs beside the labels: what a wrong approve and a wrong deny each cost, the source of each figure, and the weights the score will be reported at.

Name in the readout what the set cannot show: classes with fewer than 97 rows, faults the plant list lacks, and that built faults are cleaner than real ones. When the set comes from built faults alone, call the result a detection rate for planted faults and run recorded-outcome rows as the second check.
