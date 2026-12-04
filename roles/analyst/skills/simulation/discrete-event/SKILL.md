---
name: simulation-discrete-event
description: Discrete-event simulation of queues, servers and workflows in simpy. Entities, resources, waiting, abandonment, and checking the model against a formula or Little's law.
---

Use this when Drake asks: how long will requests wait if we add a person or a server, how many calls or jobs get lost, what happens when work arrives in bursts, does the queue formula still hold when service times are not exponential?

- Use it when things wait for a limited resource and earlier events change later ones: support inbox, approval step, render queue, a posting tool's publish worker. Use the Monte Carlo sub-skill when nothing waits.
- Map the model in four lines before coding: the entities, the resources and their capacity, the arrival process, the service time. Add the rule for a full system (lose, wait, abandon) and the queue discipline.
- Core simpy calls: `env = simpy.Environment()`, `res = simpy.Resource(env, capacity=c)`, `env.process(gen())`, `with res.request() as r: yield r; yield env.timeout(t)`, `env.run(until=T)`. Use `simpy.PriorityResource` for priorities and `simpy.Store` for items passed between steps.
- Abandonment: `req = res.request(); got = yield req | env.timeout(patience)`. If `req not in got`, call `req.cancel()` and count the abandon.
- Record per entity: arrival time, start time, end time. Compute waits from those lists. Count lost entities in their own tally, because a loss system's wait only covers those who got in.
- Draw every random time from one `np.random.default_rng(seed)` per replication, so a replication reruns with the same draws.
- Validate on a case with a formula. For one server with exponential times, mean wait in queue is `(1/mu) * rho / (1 - rho)` with `rho = lam/mu`. Little's law `L = lam * W` must hold in any run. Fix the model until it matches, then change the setup.
- One run is one sample. At rho = 0.7 and 10,000 customers per run, the run-to-run standard deviation of the mean wait is about 9% of the mean. Run 20 to 30 replications and report a `stats.t.interval`. The output-analysis sub-skill covers warm-up and run length.
- Near rho = 1 waits grow without bound and runs get long and noisy. Report rho first, and if rho is at or above 1 say so before any wait time.
- The notes' "Kingman" listing is the M/M/1 formula, which is exact here. Kingman's formula for general times adds the factor `(ca**2 + cs**2)/2`.

Worked case 1 (ISYE 3232 Dai textbook, section 2.7, as printed): arrivals 1 per 10 minutes, service rate 1 per 7 minutes, 10,000 customers. The printed simulation gives mean wait 16.20720 and the formula 16.33333. Computed example in simpy: 30 replications gave mean 16.35, standard deviation 1.41 across runs, 95% interval 15.82 to 16.87, which holds the formula. A single run (seed 0) gave 13.84, a reminder that one run is a sample.

Worked case 2 (ISYE 3232, 4CTMC notes, Example 4.6, inputs as printed): two operators, three phone lines, calls arrive at 2 per minute, service exponential with mean 5 minutes, a call that finds all 3 lines busy is lost. Computed answer: the birth-death chain gives P(3 in system) = 0.8039. Simpy, 20 replications of 20,000 minutes, gave 0.8037 with interval 0.8027 to 0.8047. Part 2 adds exponential patience with mean 10 minutes; one run (seed 0) gave 77.0% lost on arrival, 3.9% abandoned, 19.1% served. Offered load is 10 erlangs against 2 operators, so the fix is capacity, and the model shows it.

Business uses: how many people answer a client's comment inbox at a launch spike, whether the posting tool's publish queue clears before a scheduled hour, how a consulting team's intake handles a rush of requests.

Report: the model map, rho, the validation check and its gap, replications, the mean and tail wait (90th percentile) with intervals, the loss or abandon fraction, and the change that fixes it.
