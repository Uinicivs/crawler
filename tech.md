# Technical Overview

This project implements a full IR pipeline for sports-odds content: distributed crawling, Redis-backed indexing, and BM25 search (CLI/REPL/web).

## Crawler

The crawler entry point is `src.main:main`, which wires a `CrawlerEngine` (`src/crawler/engine.py`) with a `LinkExtractor`, a storage backend, and a scheduler. Execution uses `anyio` task groups to run `CONCURRENCY_LIMIT` asynchronous workers plus optional UI/log forwarding.

| Component | File | Technical role |
|---|---|---|
| Engine | `src/crawler/engine.py` | Orchestrates workers, per-domain concurrency via `anyio.CapacityLimiter`, global stop after `MAX_PAGES`, and shared stats for dashboards. Uses `httpx.AsyncClient` with connection pooling (`MAX_CONNECTIONS`, `MAX_KEEPALIVE`) and `TIMEOUT`. |
| Scheduler (in-memory) | `src/crawler/scheduler.py` | Priority queue with dedup (`visited` + `queued` sets). Boosts domains with prior yields. Stops when queue is empty and no busy workers. |
| Scheduler (Redis) | `src/scheduler/redis_scheduler.py` | Distributed ZSET queue with atomic dedup (`SADD`). Encodes depth in score (`priority * 1000 + depth`), blocks on `BZPOPMIN`, and coordinates stop via `crawler:stop`. |
| Robots cache | `src/crawler/robots.py` | Per-domain `robots.txt` cache with async locks; fail-open on fetch errors. |
| Link extractor | `src/parser/link_extractor.py` | Regex-based `href` extraction, domain allowlist, extension filters, URL normalization, and priority heuristics (live/today/recent boost; soccer/football de-prioritized). |
| Storage | `src/storage/file_storage.py`, `src/storage/mongo_storage.py` | Buffered async writes to JSONL or batched inserts to MongoDB (Motor). |
| TUI dashboard | `src/ui/dashboard.py` | Rich-based live terminal dashboard (workers, queue, errors, resource usage). |
| Web monitor | `src/monitor/server.py` | `aiohttp` SSE dashboard on `:8080`, streaming Redis metrics, activity feed, error breakdowns, and log tail. |

**Crawler Redis keys**

| Key | Type | Purpose |
|---|---|---|
| `crawler:queue` | ZSET | Priority queue of URLs (score encodes priority + depth). |
| `crawler:seen` | SET | Global dedup set for URLs. |
| `crawler:busy` | STRING | Global count of active workers. |
| `crawler:total` | STRING | Global pages collected. |
| `crawler:stop` | STRING | Stop flag shared across instances. |
| `crawler:workers` | HASH | Per-worker status (pid:worker_id → status). |
| `crawler:activity` | LIST | Recent URL activity (tail). |
| `crawler:logs` | LIST | Log ring-buffer used by the web monitor. |
| `crawler:error_types` | HASH | Error counts by exception type. |

## Indexer

The indexer entry point is `src.indexer.main:main`. It reads documents either from a compressed JSON dump (`odds_data.json.zst`) via `ijson` streaming or directly from MongoDB. For each document it builds token chunks and writes postings + metadata to Redis with pipelined writes.

| Stage | File | Implementation details |
|---|---|---|
| Corpus ingestion | `src/indexer/corpus.py` | Streamed `.zst` JSON with `zstandard` + `ijson`, or MongoDB cursor with minimal projection. |
| HTML cleaning | `src/indexer/cleaner.py` | `BeautifulSoup` + `lxml`, noise tag removal, text extraction from `<main>/<article>/<body>`, whitespace normalization. |
| Language detection | `src/indexer/lang.py` | Domain heuristic for `oddsagora.com.br`, else `langdetect` on 2k-char sample; deterministic seed. |
| Tokenize + stem | `src/indexer/nlp.py` | NLTK `word_tokenize`, stopword filtering with domain keep-list, `RSLP` (pt) / `Porter` (en) stemmers. |
| Chunking | `src/indexer/chunker.py` | Fixed-size token windows; `chunk_id = "{doc_id}:{chunk_index}"`. |
| Index writing | `src/indexer/inverted_index.py` | Redis sets for postings (`idx:term:{stem}`) and hashes for chunk metadata (`chunk:{id}`), plus `doc:{id}:chunks` for reverse mapping. Pipelines batch every 2000 ops. |
| Metrics | `src/indexer/metrics.py` | Captures throughput, index size, and posting stats; JSON export supported. |
| Export/restore | `src/indexer/export_index.py`, `src/indexer/restore_index.py` | JSONL dump/restore of postings and chunk metadata for backup/migration. |

**Indexer Redis schema**

| Key | Type | Purpose |
|---|---|---|
| `idx:term:{stem}` | SET | Posting list of chunk IDs for a stem. |
| `chunk:{chunk_id}` | HASH | `doc_url`, `lang`, `stems`, `raw`, `offset`. |
| `doc:{doc_id}:chunks` | SET | Chunk IDs belonging to a document. |
| `idx:total_chunks` | STRING | Total chunks (BM25 `N`). |
| `idx:chunk_size` | STRING | Average chunk size for BM25 (`avgdl`). |

## Searcher

Search is implemented on top of the Redis inverted index with BM25 ranking. The API supports CLI, REPL, and a web UI.

| Entry point | File | Behavior |
|---|---|---|
| CLI search | `src/indexer/search.py` | Detects query language, tokenizes/stems, retrieves candidate chunks with AND/OR logic (AND fallback to OR), then ranks with BM25. Supports `--plain` output. |
| REPL | `src/indexer/repl.py` | Interactive loop with `or:` prefix for OR queries and Rich formatting. |
| Web UI + API | `src/indexer/server.py` | `aiohttp` server on `:8888` exposing `GET /search` JSON and a static HTML UI. |

**Ranking**

BM25 (`src/indexer/ranking.py`) computes TF/IDF over chunk stems using Redis pipelines: `SCARD` per term for DF, `GET idx:total_chunks` for `N`, and `HGETALL` per candidate chunk for metadata. Scoring parameters are `K1 = 1.5`, `B = 0.75`, with `avgdl` from `idx:chunk_size`.
