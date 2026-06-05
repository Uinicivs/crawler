# 05_performance_and_tradeoffs_search.md

## Latency and Throughput Characteristics

The search layer is optimized for high-throughput, real-time querying. Relying on an in-memory Redis index, typical search latencies via the Web UI average `< 50 ms` end-to-end.

The speed is heavily attributed to keeping calculations as close to Redis as possible, utilizing asynchronous I/O (`redis.asyncio`), and aggressively pipelining commands. Once candidate chunks are fetched, the BM25 math executes locally in Python. This split architecture scales well for reads but is CPU-bound on the application server during the scoring of massive candidate sets.

## Trade-offs in Candidate Retrieval

The fundamental architectural trade-off in the search layer lies in the candidate retrieval modes implemented in `search.py`.

*   **AND Mode (SINTER)**: The `SINTER` command executes entirely within Redis in time proportional to the smallest set size multiplied by the number of sets. It is highly efficient because it minimizes the data transferred over the network to the Python layer. However, its strictness often hurts recall, especially for long-tail queries.
*   **OR Mode (Union)**: Instead of a native `SUNION`, the application uses `SMEMBERS` to pull all lists into Python and unions them via `set.update()`. This maximizes recall but requires transferring significantly more data across the network to the Python runtime, putting pressure on memory and CPU to deserialize the IDs before scoring.

## Limits and Constraints

*   **Redis Round-trips**: To minimize latency, the scoring phase is strictly limited to three pipeline round-trips:
    1.  Fetching Document Frequencies (DFs) via `SCARD`.
    2.  Fetching the global chunk count.
    3.  Fetching the massive chunk metadata payloads via `HGETALL`.
*   **Payload Size Overhead**: The most expensive operation in the search flow is the `HGETALL` pipeline. When `OR` mode retrieves thousands of candidates, pulling the full `raw` and `stems` text for every chunk saturates network bandwidth. The system mitigates this partially by relying on small `chunk_size` defaults (100 tokens), keeping individual hash payloads small.
*   **Top-K Limits**: The Web UI enforces a strict ceiling (`min(int(k), 50)`) on the number of results returned to the client. This guards against massive DOM updates and huge JSON payload serialization in `aiohttp`. However, internally, the BM25 algorithm still scores the *entire* retrieved candidate set before sorting and slicing the top $K$, making the CPU cost proportional to the number of matches, not $K$.