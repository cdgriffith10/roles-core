---
name: information-measures-entropy
description: Measure how spread out or concentrated counts are across categories with scipy.stats.entropy, effective number of categories, Simpson index, HHI and a small-sample correction.
---

Use this when: is this client's content mix varied or lopsided? How concentrated is revenue across clients? How many formats carry the mix in practice?

- Turn counts into shares: `p = counts / counts.sum()`. Drop zero-count categories from the sum; they add nothing to entropy.
- `scipy.stats.entropy(p, base=2)` gives bits. Maximum is `log2(k)` for k categories, reached when all shares are equal. Zero means one category holds everything.
- Convert to an effective number of categories: `2 ** H` in bits, or `np.exp(H)` in nats. It reads as "this mix behaves like N equal categories", which Drake can say to a client.
- Concentration alternatives: Simpson `(p**2).sum()`, its inverse (the effective number when big categories count more), and HHI, which is `10000 * (p**2).sum()`. Under 1,500 is spread out and above 2,500 is concentrated, by the antitrust convention; for a client list, pick your own cutoff and state it.
- The entropy and the Simpson inverse differ in how they treat small categories. Entropy counts them more. Report one, and state which.
- Compare mixes with the same category list. A new category with one post moves entropy a little and the category count a lot.
- Plug-in entropy from a sample runs low, most for small n and many categories. The Miller-Madow fix adds `(k_seen - 1) / (2 n)` nats, where `k_seen` is the number of nonzero categories.
- Entropy ignores meaning: two categories that look alike count as distinct. For similar items use the Vendi skill with a similarity function.
- Entropy tracks a shift over time. Compute it per week on the same categories and plot it; a drop means the mix is narrowing.
- Report shares beside the entropy; one number hides which category dominates.

Computed example (script scratchpad/sub/information-measures/ent.py):
- A client's 100 posts by format, counts 50, 30, 10, 5, 5.
- Entropy 1.785 bits against a maximum of 2.322, so the effective number of formats is 3.447 of 5.
- Simpson index 0.355, inverse 2.817, HHI 3,550.
- Sampling bias: true entropy of shares 0.40, 0.30, 0.15, 0.10, 0.05 is 2.009 bits. The average plug-in estimate is 1.851 at n=20, 1.979 at n=100 and 2.006 at n=1000. Miller-Madow at n=20 gives 1.975.

Business uses: check a client's content mix before and after a plan change; measure how dependent the firm is on a few clients; see whether matches on the platform spread across user types.

Report: the categories and counts, entropy in bits with the effective number, the concentration index used, n, and whether a small-sample correction was applied.
