---
name: "how"
description: "Walk through how a part of the codebase works (or where new code belongs) by reading the code and CODEBASE_MAP.md. Use for 'how does X work?'"
disable-model-invocation: true
---

# How
Adapted from pstack by Lauren Tan (MIT); see references/LICENSE-pstack.md.

Answer "how does X work?" by reading the actual code. Also use it for placement questions ("where should this live?", "which layer owns this?") and as a walkthrough before changing something. The goal is the explanation a senior engineer would give someone onboarding onto the subsystem: enough to build a working mental model, not annotated source code.

Default project: the repo you are in. This skill is read-only. Do not edit code, commit, or push.

## Steps

1. **Pin down the question.** Restate what you think the owner is asking in one sentence. If the scope is vague, pick the most likely reading from the conversation (recent files, the feature just discussed), say it, and keep going. He can redirect.
   Done when: you have a one-sentence question and a named target (screen, class, flow, or layer).

2. **Orient with `codegraph` and the map.** Run `codegraph callers|skeleton|deps|card` first when `codegraph` is available; check `CODEBASE_MAP.md` if present (treat it as a hint, not proof—flag staleness). Fall back to `git grep` for entry points, callers and callees.
   Done when: you have a starting list of files and symbols to read.

3. **Decide simple or complex.** When in doubt, choose simple.
   - Simple: one module, one utility, one function, or one entry point. Go to step 4.
   - Complex: a flow that crosses several layers or files, a cross-cutting feature, or a full overview. Go to step 5.
   Done when: you have picked a path and, for complex, written down 2-4 distinct exploration angles (for example "domain types & schema", "pure core transitions", "edge adapters & persistence", "CLI/API entry points").

4. **Simple path: explore and explain yourself.** Follow the exploration pattern in `references/explorer-prompt.md` (entry point, trace the flow, key types, boundaries, non-obvious bits) using `codegraph`, `rg`, and file reads. Read the code. Do not guess from names. Then write the answer using `references/explainer-prompt.md`. Go to step 7.
   Done when: every file and function you mention is one you actually opened.

5. **Complex path: spawn explorers.** For each angle, spawn a read-only subagent named `how-explore-<angle>` with `references/explorer-prompt.md`, the question, the angle, and the relevant starting paths (at most 4 explorers in parallel; use cheaper fast models like Carbon/Sonnet or Hydrogen/Haiku for gathering, and write step 6 synthesis on your stronger model).
   Done when: you have one findings report per angle (or a noted failure for any that did not return).

6. **Synthesize.** Merge the reports yourself using `references/explainer-prompt.md`. Reconcile overlaps. Where explorers disagree, open the code and check. Fill small gaps by reading. Do not re-explore from scratch.
   Done when: there are no unresolved contradictions, and any open questions the explorers flagged are either answered or listed under Gotchas.

7. **Present.** Reply with the explanation itself, not a report of what you did. Use the sections from the explainer template, dropping any that do not apply: Overview, Key Concepts, How It Works, Where Things Live, Gotchas. For a placement question, end with a direct answer: which file or layer, and the existing pattern it should follow.
   Done when: the first two sentences answer the question on their own, and every claim points to a real `file` or `function`.

## Rules

- Read-only. No edits, commits, pushes, or builds.
- Ground every claim in code you opened. If you could not trace something, say "I couldn't find how X connects to Y" rather than filling the gap.
- Keep it concrete and direct: cite exact symbols (`router.dispatch()` calls `core.plan()`), not vague layer abstractions.
- Chat formatting: no tables, short lines, bullet lists. In chat, draw diagrams as ASCII inside a code block, about 60 characters wide at most. Use Mermaid only when writing to a Markdown file. Draw a diagram only when it helps more than prose.
- No big code dumps. Quote a few lines only when the point depends on them.
- If the map is stale, say so. Don't silently trust it.
