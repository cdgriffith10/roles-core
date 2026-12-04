---
name: process-flow-finite-buffers
description: Pipelines with a cap on waiting room. Blocking and starving between stages, lost or turned-away work, the M/M/1/b model, Erlang B for loss, and how buffer size trades throughput against WIP and wait.
---

Use this when Drake asks: what does a cap on the queue cost in output? How big should the buffer be? How much work do we turn away or block upstream? Is the cap worth the shorter wait?

- Name what happens at a full buffer. Blocking: the upstream stage holds its finished item and stops. Loss: the arrival is turned away (a full inbox, a rejected request). The model differs, and so does who feels the cost.
- Blocking-after-service line with two stations: station 1 never starved, exponential times, B buffer spaces between them. The M/M/1/b analogy applies with b = B + 2 (the buffer, one in service at station 2, and one held at station 1).
- With u = (arrival rate) / (station 2 rate) and states n = 0 to b: p_n = u^n / (sum of u^k for k = 0 to b). Compute it in numpy as `p = u ** np.arange(b + 1); p /= p.sum()`. Then WIP = sum of n × p_n, TH = arrival rate × (1 − p_b), CT = WIP / TH. The share blocked or lost is p_b.
- Throughput of a capped line is below the bottleneck rate even when the bottleneck is busy. The loss shrinks as the buffer grows, with sharply diminishing returns past a few spaces.
- Little's law applies to the capped box with the effective rate: L = TH × W, where TH counts accepted items only. Using the raw arrival rate overstates the wait.
- Loss with no waiting room (c servers, Poisson arrivals, offered load a = lambda × E[S]): Erlang B, found by the recursion B(0) = 1 and B(k) = a × B(k − 1) / (k + a × B(k − 1)). The turned-away share is B(c).
- Choose the buffer by cost: the value of throughput lost against the holding cost of WIP and CT saved. Tabulate TH, WIP and CT across B = 0, 1, 2, 5, 10 and look for the knee.
- In a line of three or more stations blocking cascades upstream; do not extend the two-station formulas. Simulate with `simpy.Store(env, capacity=B)`, where `yield buf.put(item)` blocks on a full store.
- Check the formula against a simulation run of at least 1,000,000 time units, and report both.
- Trap: a cap can hide demand. Count the turned-away items as lost arrivals when you estimate demand.

Worked case (ISYE 4112, ch3 slides, Finite Buffers example; inputs as printed): station times 21 and 20 minutes, B = 2 so b = 4. Printed results: WIP 1.9025 jobs, TH 0.0390 jobs per minute (18% below the 0.0476 of unlimited buffers), CT 48.5 minutes against 420 with unlimited space. Rerun in numpy: WIP 1.9025, TH 0.03900, CT 48.8 (the slide's 48.5 differs in the last digit), and 18.1% of the time the line is blocked. A `simpy` run gave TH 0.0388.

Computed table, same line: TH per minute for B = 0, 1, 2, 5, 10, 50 is 0.0325, 0.0366, 0.0390, 0.0426, 0.0449, 0.0474, against 0.0476 unlimited. Erlang B with 3 servers and offered load 10 turns away 73.2% of arrivals.

The same math covers a posting tool that rejects jobs above a queue limit, a cap on open client threads per account manager, a matching platform with a limit on concurrent sessions, and a consulting firm that closes intake above a set number of projects.

Report: the full-buffer rule (block or lose), b, TH, WIP, CT and blocked or lost share, the table across buffer sizes, and the simulation check.
