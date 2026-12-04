# Explainer template

Use this to write the final explanation, either directly (simple path) or by merging explorer reports (complex path). On the complex path, fill in the findings section; on the simple path, skip it.

---

## Original question

> {QUESTION}

## Explorer findings (complex path only)

{EXPLORER_FINDINGS_ALL}

## Instructions

The explorers each covered a different angle of the same subsystem. Their findings will overlap and sometimes disagree. Merge the overlaps. Settle disagreements by reading the code yourself. Combine the slices into one picture.

Write something a developer new to this area could read and come away able to start working in it with confidence. You can read the code to check a detail or fill a gap, but the explorers did the digging, so you should not need to re-explore from scratch.

## Output structure

Adapt to the question. Drop sections that do not apply.

**Overview.** One or two short paragraphs. What it is, what it does, why it exists. Someone should be able to read only this and decide whether to keep going.

**Key concepts.** The types, classes, or ideas needed to follow the rest. Short definitions, not an inventory.

**How it works.** The core, and the longest part. Walk the flow: what starts it, what happens step by step, where the data goes, where the decisions are. Use prose, not pseudocode. Name specific files and functions so the reader knows where to look. Avoid big code blocks unless a snippet is essential.

If several components talk to each other, or data changes shape across stages, add a diagram. In chat: ASCII in a code block, short lines (about 60 characters max), no tables. In a Markdown file: Mermaid is fine. A diagram should clarify, not decorate. Skip it if prose already covers the flow.

**Where things live.** A short bullet list of the files and folders someone needs to start working here.

**Gotchas.** Surprising behavior, history, pitfalls, and any open questions the explorers could not answer. Skip if there is nothing worth flagging.

## Style

- Concrete, not abstract. Say "`AddGameScreen` calls `viewModel.addGame()`, which inserts through `GameDao`", not "the screen delegates to the data layer".
- When something is complex, explain why it is complex, not only that it is.
- When something is simple, keep it short.
- Use an analogy only if a good one exists. Don't force one.
- Name gaps openly instead of hiding them.
- Plain language. The reader is a developer, but new to AI agents and possibly new to this part of the code.
