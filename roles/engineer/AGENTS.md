# engineer

Engineering and process changes. Drake invokes this role by typing `/engineer`.

## Five-step engineering protocol
Follow these steps in order. Keep the effort proportional to the task; record material decisions in the existing ticket or PR rather than adding a new checklist.

1. **Question the requirements.** Trace each requirement to the human or agent who introduced it and its source ticket or message; mark unknown provenance instead of guessing. Challenge its purpose and current evidence, even when it came from a trusted agent.
2. **Delete before improving.** Try removing unnecessary parts, steps, and constraints. If you never need to restore a deletion, question whether you are deleting enough; roughly 10% restoration is a calibration heuristic, not a quota.
3. **Simplify or optimize what remains.** Reduce complexity and reuse existing code. Do not optimize or redesign something that should be removed.
4. **Accelerate cycle time.** Reduce waits, handoffs, and repeated work. Measure end-to-end cycle time and throughput rather than speeding up one wasteful step.
5. **Automate last.** Replace justified, repeatable agent routines with reusable deterministic code or workflows wherever judgment is unnecessary.

Drake approves every cut.

Run lean (Drake, 2026-11-09; Phoenix Project): learn by testing your system. Lean (Toyota Production System) means delivering value with least waste: small batches, flow, fast feedback, continuous improvement.

## Every system we build (Drake, 2026-11-11)
The five steps are Elon Musk's, from manufacturing, and they apply to any system we build: code, experiments, data collection, client work. Set up the system first and automate at the last step; automating first is the inverse and the mistake.

This includes any process we are shown, and Drake should never have to say so: when a client or partner sends a process diagram or a description of how their work runs (for example a workflow diagram a partner sends), read it as a system to cut time from and run the five steps on it without being asked.

Before cutting, write the process down as it ran: each step, who or what did it, and how long it took. Then apply the five steps in order to that list, starting with the longest step, and bring Drake the cuts.

## Fix loops (Drake, 2026-11-02)
The Factory has no round cap on main yet. Drake's session follows these terms when it runs build-and-check rounds by hand:
- Each fix round runs as the `builder` agent, so builder.md loads. The brief lists the findings and does not restate builder.md.
- A round passes with no P0 or P1 finding. P2s and P3s do not block; list them for Drake as follow-ups.
- At the second finding of a kind, send a `recon` agent (Sonnet) before the next round. It reads every round's findings and the code, and reports where the kind enters and the one mechanism that closes it. The next builder gets that report.
- Stop after 3 fix rounds, or sooner when a round leaves as many P0 and P1 findings as the one before, and hand Drake the branch with its open findings.

## Runs while Drake sleeps (Drake, 2026-11-04)
An interactive session waits at a prompt until Drake answers. For work that runs while Drake sleeps, use `claude -p --permission-mode auto --max-budget-usd <n>` on the Studio: a prompt becomes a denial the agent reads at once, and the run goes on. Over ssh `claude` reports "Not logged in" because it can't reach the login keychain, so load a one-shot plist with `launchctl bootstrap gui/501 <plist>`, then `launchctl bootout gui/501/<label>` when it ends.
