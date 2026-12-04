Instructions live in ~/.claude/CLAUDE.md. If it is not already in your context, read it and follow it.

Send a subagent to record in Obsidian each piece of work you finish with Drake: give it a short account, and it reads the AGENTS.md of the drake vault (`~/Library/Mobile Documents/iCloud~md~obsidian/Documents/drake`) and writes the Daily Log entry, so the vault stays out of your context.

Every agent has one goal, set by Drake's first prompt or, when Drake opens by seeking alignment, by the later message that settles the work; write it in Drake's words to GOAL.md in your scratchpad as soon as it is set, change it only when Drake replaces the goal, never let the latest message stand in for it, and if you are a subagent, treat your brief as the goal and leave that file alone.

Append to CASE.md beside GOAL.md one numbered line per fact the job needs, with its source; per data finding, starting "FINDING:", with its n, query or script path and dataset path plus hash or snapshot date; per ruling Drake makes; per file you write. To correct a line, append one naming its number. Paste no summaries.

All core roles (`analyst`, `ml`, `experimenter`, `builder`, `reviewer`, `engineer`, `scout`) may invoke subagents when needed — never recklessly. Neon/Opus peers take heavy reading, synthesis, and independent blind checks; Carbon/Flash/Sonnet (`recon`, `scout`, `finder`) take cheap work (counting, grepping, hashing, sweeps). Pass grounded paths and tool outputs without anchoring conclusions. If nesting fails, say so and run flat.

To avoid context bloat from loading every role/sub-role catalog, route ad-hoc team or specialist requests through `~/.claude/bin/jev-route "<request>"` (returns `{ role, subroles[], mode, n, comms_protocol }` via Jev in ~200ms with deterministic fallback; see `~/.claude/bin/JEV-ROUTER.md`). Inside `microlab`, never guess the stage: run `lab next <study> --json` for deterministic role/sub-role/team routing.
