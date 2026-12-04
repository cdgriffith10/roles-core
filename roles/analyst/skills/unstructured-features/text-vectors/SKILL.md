---
name: unstructured-features-text-vectors
description: Turn captions, comments, reviews and bios into numeric columns with scikit-learn TfidfVectorizer, TruncatedSVD, LatentDirichletAllocation and cosine similarity, all run locally.
---

Use this when: which words separate the posts that did well? How alike are two captions? Can I group comments by topic without labels?

- Start with counts and tf-idf. `TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=5, sublinear_tf=True)` returns a sparse matrix, one row per text, one column per term. Keep it sparse.
- Set `min_df` to drop words that appear in only a few texts. With few rows, a rare word becomes a perfect predictor by chance.
- Fit the vectorizer on training rows only, then call `transform` on the rest. Fitting on all rows leaks the vocabulary and the idf weights.
- Read `v.get_feature_names_out()` with the top weights per text or per group. A model with a readable vocabulary can be checked; one on opaque columns cannot.
- `cosine_similarity(X)` gives a 0 to 1 similarity between texts. It sees shared words only. Two captions with the same offer in different words can score low.
- `TruncatedSVD(n_components, random_state=0)` squeezes the sparse matrix to a few dense columns for clustering or regression. Check `explained_variance_ratio_.sum()` and read the top terms of each axis before naming it.
- `LatentDirichletAllocation(k, random_state=0)` on `CountVectorizer` counts (not tf-idf) gives topic shares per text. It needs hundreds of texts to be stable. Rerun with other seeds; topics that change are noise.
- Strip hashtags, handles and URLs into their own count columns first. A client's own hashtag will dominate every other word.
- Sentence embeddings from a local model suit similarity and grouping better than tf-idf. Download the model once, pin its version, and record it. This skill's scripts did not run one.
- Compare any text feature against a baseline of length, post time and format. Many of the apparent text effects are length effects.

Computed example (script scratchpad/sub/unstructured-features/text.py):
- 8 short salon captions, 65 unigram and bigram terms.
- Two promo captions, "50 percent off ... book now" and "book your balayage appointment ... this weekend", have cosine 0.115, because they share only "book" and "weekend".
- The first caption against another 50-percent-off caption scores 0.363, and against a team-intro post 0.0.
- LDA with 3 topics on 8 texts puts the balayage promo with the blog posts, so 8 texts are too few for topics.

Business uses: find the words in a client's best-performing captions; sort incoming comments into themes for a report; compare profile bios on the matching platform.

Report: the vectorizer settings, the vocabulary size, the fit-on-train rule, the top terms behind each finding, and the length baseline.
