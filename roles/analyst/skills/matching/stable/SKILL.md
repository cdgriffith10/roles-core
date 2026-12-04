---
name: matching-stable
description: Two-sided matching where each side ranks the other and either can walk away. Gale-Shapley deferred acceptance with the matching library, blocking-pair checks, and capacities.
---

Use this when Drake asks: will these pairs stay put, or will someone leave for a better offer? Which side should propose? How much does the stable match cost against the lowest-cost pairing?

- Collect a ranked list from each side. Scores from a model become ranks by sorting. Say who ranks whom and from what data; a rank built from a compatibility score is an assumption until the people confirm it.
- A pair `(p, r)` blocks a matching when `p` prefers `r` to its partner and `r` prefers `p` to its partner. A matching with zero blocking pairs is stable.
- Call `matching.games.StableMarriage.create_from_dictionaries(suitor_prefs, reviewer_prefs).solve()`. The first argument proposes. Swap the arguments to flip the proposing side (`pip` package `matching`, run with `uv run --with matching`).
- The proposing side gets its best stable partner, the other side its worst. Run both directions and show Drake how many pairs change. Zero changes means the stable match is unique.
- The call needs equal-size sides and raises `ValueError` otherwise. For unequal sides or partial lists, use the capacity form below with every capacity set to 1.
- Capacity (one reviewer takes several): `matching.games.HospitalResident.create_from_dictionaries(resident_prefs, hospital_prefs, capacities)`. Residents propose; a hospital keeps its best up to capacity.
- Incomplete lists work in the capacity form: a person who lists only acceptable partners stays unmatched when no listed partner is free. Report the unmatched.
- Write the 12-line deferred-acceptance loop yourself when you need to audit the library, and compare the two outputs.
- Stable and cheap pull apart. A lowest-total-rank assignment from `linear_sum_assignment` often has blocking pairs. Report the extra total rank that stability costs.
- Stability assumes people act on ranks alone. Add price, distance or timing as hard rules by deleting pairs from the lists.
- Check in code: count blocking pairs, list unmatched, and give each side's average rank received.

Computed example: proposers a1, a2, a3 rank b1, b2, b3 as (b1, b2, b3), (b2, b1, b3), (b1, b2, b3); the b side ranks proposers as b1: a2, a1, a3; b2: a1, a2, a3; b3: a1, a2, a3.
- A proposes: a1-b1, a2-b2, a3-b3, zero blocking pairs. B proposes: b1-a2, b2-a1, b3-a3. Both are stable and differ in two pairs.
- `linear_sum_assignment` on the summed ranks picks a1-b3, a2-b2, a3-b1 with total rank 5. It has two blocking pairs, (a1, b1) and (a1, b2). The stable match totals 6.
- With capacities (`HospitalResident`), residents r1 to r3 all prefer h1 then h2, h1 holds 2 and ranks r3, r1, r2, h2 holds 1: h1 takes r3 and r1, h2 takes r2.

The same rules fit a platform that pairs people on profile data, creators with client campaigns, or interns with consulting projects.

Report: who ranks whom and the source of each ranking, the proposing side, the matching, blocking pairs (zero), unmatched, and the change when the other side proposes.
