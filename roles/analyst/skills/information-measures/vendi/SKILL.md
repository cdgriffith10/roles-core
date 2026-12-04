---
name: information-measures-vendi
description: Compute the Vendi Score with numpy eigenvalues, choose and tune the similarity kernel (cosine, scikit-learn rbf_kernel), compare sets of different size, and read the order-q variant.
---

Use this when: how many distinct ideas are in this set of captions or answers? Is the kernel I picked deciding the result? Can I compare a set of 30 with a set of 200?

- Code, with `K` an n by n similarity matrix with ones on the diagonal: `w = np.linalg.eigvalsh(K / n); w = w[w > 1e-12]; vendi = np.exp(-(w * np.log(w)).sum())`. Identical items give 1 and n mutually unrelated items give n.
- The kernel must have a unit diagonal and be positive semidefinite. Cosine similarity on text vectors and `rbf_kernel(X, gamma=g)` both qualify. Raw correlation matrices with negative entries can break it.
- Cosine on tf-idf counts shared words only. Paraphrases look distinct and the score runs near n. Use cosine on sentence embeddings when meaning matters, and say which model.
- For `rbf_kernel`, gamma sets the score more than the data does. Set gamma from the median pairwise squared distance (gamma = 1 / median) and report it, or sweep gamma and show the curve.
- Exact duplicates add nothing: a set doubled by copies keeps its score. This makes the score a check on repeated content.
- The score rises with set size, up to n. For sets of different size, draw 50 random subsets of the smaller size from the larger, average their scores, and compare.
- Order q matters. The default (q = 1) is exp of the entropy. For q = 2 use `1 / (w ** 2).sum()`; it weights the big clusters of near-identical items more and gives a smaller number.
- Pair the score with a quality column (engagement, accuracy). A diverse set of bad posts is not a good set.
- Use the eigenvalues for insight: a few large ones means a few themes dominate.
- Report n beside every score. A score of 7 from 30 items and a score of 7 from 200 mean different things.

Computed example (script scratchpad/sub/information-measures/vendi.py):
- Check: 6 identical items score 1.000, 6 orthogonal items score 6.000.
- Six salon captions with cosine on tf-idf: 5.974, with stop words removed 5.954. The two offer captions ("50 percent off book now", "half price book today") count as separate ideas because they share one word.
- 30 random points in 5 dimensions with rbf kernel: gamma 0.01 gives 1.52, 0.1 gives 6.89, 1 gives 28.09, 10 gives 30.0. The same data spans 1.5 to 30 by kernel alone.
- Doubling the 30 points with copies leaves the score at 6.89. Order q=2 on the same data gives 3.62 against 6.89 for q=1.
- 200 points score 9.95; the average of 50 random 30-point subsets scores 7.03.

Business uses: check that a month of scheduled captions for a client is not one idea repeated; compare diversity of two ghostwriters' drafts; check that profiles shown to a user on the matching platform vary.

Report: n, the similarity function and its settings (gamma, embedding model), the order q, the subsample size if any, and the quality measure beside it.
