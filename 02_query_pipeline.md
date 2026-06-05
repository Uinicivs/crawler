# 02_query_pipeline.md

## Query Flow

When a user submits a query via any interface, the text travels through a deterministic, multi-stage pipeline defined primarily in `src/indexer/search.py`.

1.  **Language Detection (`detect_lang` in `src/indexer/lang.py`)**: The pipeline attempts to determine the language of the query to apply the correct stemming algorithms. It defaults to evaluating a sample of the text, falling back to English (`"en"`) if detection fails or the input is too short.
2.  **Tokenization and Stemming (`tokenize_and_stem` in `src/indexer/nlp.py`)**: Based on the detected language, the query is split into tokens. Domain-specific stopwords (e.g., "odds", "gol") are preserved, while standard stopwords are stripped. The tokens are then reduced to their morphological roots using the RSLP stemmer (Portuguese) or the Porter Stemmer (English). If stemming produces no tokens, the lowercase raw query is used as a fallback.
3.  **Candidate Retrieval**: The query stems are mapped to Redis keys (`idx:term:{stem}`). The system then queries Redis to retrieve a set of candidate `chunk_id`s that contain the query terms.
4.  **Ranking**: The retrieved candidate chunks are passed to the BM25 scoring function (`bm25_score` in `src/indexer/ranking.py`) to determine their relevance to the query stems.

## AND/OR Modes and Fallback Logic

The retrieval strategy for candidate chunks operates in two modes:

*   **AND Mode (Default)**: Employs the Redis `SINTER` command to find the exact intersection of posting lists for all query stems. A chunk must contain *all* stemmed terms to be retrieved. This guarantees high precision but can result in zero matches if terms are spread across different chunks of the same document.
*   **OR Mode**: Uses `SMEMBERS` in a loop (accumulated in Python via `set.update()`) to compute the union of the posting lists. A chunk only needs to contain *at least one* query term. This maximizes recall, relying heavily on the subsequent BM25 scoring to surface the most relevant multi-term matches to the top.

**Automatic Fallback (`search.py`)**: If the pipeline is executing in "AND" mode and `SINTER` returns an empty set of `chunk_ids`, the system automatically falls back to "OR" mode. It fetches the union of the sets and appends a `(fallback)` notation to the reported mode (e.g., `or (fallback)`), ensuring the user still receives the best partial matches rather than a dead end.

## Error Handling and Response Shaping

Errors encountered during the retrieval pipeline (e.g., Redis connection issues) propagate back to the calling interface.

*   **API (`src/indexer/server.py`)**: Exceptions raised by the `search()` function are caught and serialized into a JSON response with a `500 Internal Server Error` status (e.g., `{"error": "str(exc)"}`). 
*   **REPL/CLI**: Errors are caught and printed to stderr using Rich formatting (e.g., `[red bold]Erro:[/red bold]`).

**Response Shaping**: The `search()` function standardizes the output. It trims the results to the top `$k` items, injects the `chunk_id` into the metadata dictionary, and rounds the BM25 score to four decimal places. This normalized list of dictionaries is then passed to the presentation layer.