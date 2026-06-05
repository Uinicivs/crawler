# 03_ranking_bm25.md

## BM25 Implementation Details

The ranking layer uses the Best Match 25 (BM25) probabilistic model to score retrieved candidate chunks against the user's query. The logic resides entirely in `src/indexer/ranking.py` (`bm25_score`).

BM25 improves upon standard TF-IDF by introducing **Term Frequency (TF) saturation** and **Document Length Normalization**. The implementation utilizes the following configured parameters:

*   **`K1 = 1.5`**: Controls the term frequency saturation curve. As a term appears more frequently in a chunk, its contribution to the final score asymptotically approaches $K1 + 1$ rather than scaling linearly.
*   **`B = 0.75`**: Controls the degree of document length normalization. $b=0.75$ means the score is heavily, but not entirely, penalized if a chunk is longer than the average document length.
*   **`avgdl`**: The average document length across the corpus. It is dynamically fetched from the Redis key `idx:chunk_size` (defaulting to 100.0 if missing).

The core calculation per term is:
`score += idf * ( (tf * (K1 + 1)) / (tf + K1 * (1 - B + B * doc_len / avgdl)) )`

## Redis Pipelines for Scoring Data

To calculate the exact BM25 scores efficiently in Python, the ranker needs term-level and chunk-level statistics. To minimize network latency, it executes asynchronous, non-transactional Redis pipelines:

1.  **Document Frequencies (DF)**: A pipeline of `SCARD` commands is executed for each query stem (`idx:term:{stem}`). This returns the total number of chunks containing each term, required to calculate the Inverse Document Frequency (IDF).
2.  **Total Chunks ($N$)**: The system fetches `idx:total_chunks` via a standard `GET`. If absent, a slow `SCAN` fallback counts keys matching `chunk:*`.
3.  **Chunk Metadata Fetch**: A pipeline of `HGETALL` commands is executed to pull the full hash payload for every candidate `chunk_id` (`chunk:{cid}`).

## Scoring Outputs and Ordering Behavior

For each chunk, the scoring loop iterates over the query stems. It calculates the `tf` by counting occurrences of the stem in the chunk's stored `stems` field (falling back to the `text` field for backward compatibility). It calculates the `idf` using the pipeline-fetched $N$ and DF variables.

**Output Structure**: The `bm25_score` function outputs a list of tuples: `[(chunk_id, score, meta_dict), ...]`.

**Ordering**: Before returning to the `search()` pipeline, the list of tuples is sorted in descending order based on the computed float `score`. The top $K$ items are then sliced off in `search.py`, ensuring only the most probabilistically relevant chunks are passed to the presentation layer.