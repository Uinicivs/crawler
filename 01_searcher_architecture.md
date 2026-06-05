# 01_searcher_architecture.md

## Searcher Component Diagram

```text
┌─────────────────────────────────────────────────────────────────────┐
│                      SEARCHER LAYER                                 │
│                                                                     │
│  User Query                                                         │
│       │                                                             │
│       ▼                                                             │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                     Interfaces                              │    │
│  │  Web UI/API       │    REPL             │    CLI            │    │
│  │ (server.py)       │   (repl.py)         │   (search.py)     │    │
│  └───────────────────┴─────────────────────┴───────────────────┘    │
│                              │                                      │
│                              ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                     Query Pipeline                          │    │
│  │  Language Detection (lang.py)                               │    │
│  │  Tokenization & Stemming (nlp.py)                           │    │
│  └───────────────────────────┬─────────────────────────────────┘    │
│                              │                                      │
│                              ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                     Retrieval & Ranking                     │    │
│  │  Candidate Retrieval (AND/OR modes) (search.py)             │    │
│  │  BM25 Scoring (ranking.py)                                  │    │
│  └───────────────────────────┬─────────────────────────────────┘    │
│                              │                                      │
│                              ▼                                      │
│                            Redis                                    │
│                 (Inverted Index & Metadata)                         │
└─────────────────────────────────────────────────────────────────────┘
```

## Entry Points and Interfaces

The searcher layer exposes three primary interfaces to interact with the underlying inverted index:

*   **CLI (`src/indexer/search.py`)**: A command-line interface for executing single queries. It accepts search terms, the number of desired results (`-k`), and the query mode (`--mode and|or`). It can output formatted rich text or raw plain text (`--plain`) for scripting integration.
*   **REPL (`src/indexer/repl.py`)**: An interactive terminal environment built with `rich`. It provides an ongoing session for issuing multiple queries without reloading the application. It supports prefixing queries with `or:` to quickly toggle search modes.
*   **Web UI / API (`src/indexer/server.py`)**: An asynchronous HTTP server built with `aiohttp` exposing a REST API (`/search`) and a vanilla HTML/JS frontend (`/`). This interface enables web-based interaction, providing highlighted snippets and clickable result URLs.

## Redis Interactions and Key Patterns

The searcher layer acts exclusively as a consumer of the pre-built Redis index. All interactions are read-only and designed for high-throughput, low-latency retrieval.

The searcher queries the following specific Redis key patterns:

*   **`idx:term:{stem}` (Set)**: The posting list for a specific stemmed term. Contains the IDs of all chunks where the stem appears. The search layer uses `SINTER` for exact matching (AND) and `SMEMBERS` for broader retrieval (OR), as well as `SCARD` to retrieve document frequencies (DF) for BM25 calculations.
*   **`chunk:{chunk_id}` (Hash)**: Stores the metadata and contents of a specific chunk. The searcher uses `HGETALL` to retrieve the chunk's text (for snippets), URLs, detected language, and stemmed token list (for calculating term frequencies during ranking).
*   **`idx:total_chunks` (String)**: A global counter storing the total number of chunks ($N$). Retrieved via `GET` to compute the Inverse Document Frequency (IDF) component of the BM25 formula.
*   **`idx:chunk_size` (String)**: The configured average document length (`avgdl`). Retrieved via `GET` to perform document length normalization in the BM25 formula.