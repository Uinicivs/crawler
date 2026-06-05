You are an expert technical writer and systems architect. Create a **series of NotebookLM-ready documents** that together form a complete, in-depth technical overview of the **ranking + presentation (searcher) layer only**. The goal is to enable NotebookLM to generate a polished technical presentation. Each document must be **highly technical**, precise, and grounded in the actual codebase.

## Output requirements
1. Produce **multiple separate documents**, each with a clear title and filename. Use the filenames exactly as listed below.
2. Each document must be **standalone**, with enough context to be read independently.
3. Use **clear sections**, short paragraphs, and concise bullets where needed.
4. Include **code-accurate details** (function names, Redis key patterns, data structures, configuration variables).
5. Use **plain Markdown** (no mermaid). If you need diagrams, use ASCII boxes/arrows.
6. Cite the **source file paths** where each major claim comes from.
7. Assume the audience is technical (engineers/data scientists).
8. Avoid marketing fluff; focus on architecture, data flow, algorithms, and trade-offs.

## Scope (strict)
Focus **only** on the searcher layer: ranking, retrieval logic, and presentation interfaces (CLI/REPL/Web UI/API). **Do not** cover crawler, storage ingestion, or indexing pipeline details, and **do not** document anything pre‑indexer (including the indexer itself). You may mention the existence of a Redis index only insofar as the searcher consumes it.

## Documents to produce (exact filenames)
1. `01_searcher_architecture.md`
   - Searcher component diagram (ASCII)
   - Entry points and interfaces (CLI, REPL, Web UI/API)
   - Redis interactions and key patterns referenced by the searcher

2. `02_query_pipeline.md`
   - Query flow: detect language → tokenize/stem → candidate retrieval → ranking
   - AND/OR modes and fallback logic
   - Error handling and response shaping

3. `03_ranking_bm25.md`
   - BM25 implementation details and parameters (`K1`, `B`, `avgdl`)
   - Redis pipelines for DF, chunk metadata fetch, and total chunks
   - Scoring outputs and ordering behavior

4. `04_presentation_interfaces.md`
   - CLI output and flags
   - REPL UX and command syntax
   - Web UI (HTML/JS) and API endpoints
   - Snippet generation and highlighting behavior

5. `05_performance_and_tradeoffs_search.md`
   - Latency and throughput characteristics for search
   - Trade-offs in candidate retrieval (SINTER vs union)
   - Limits (top‑k, payload size, Redis round‑trips)

## Sources (must be used)
Read and cite these files at minimum:
- `src/indexer/search.py`
- `src/indexer/ranking.py`
- `src/indexer/server.py`
- `src/indexer/repl.py`
- `src/indexer/lang.py`
- `src/indexer/nlp.py`
- `src/config/settings.py`
- `relatorio/RELATORIO_FINAL.md` (search/ranking sections only)

## Output format
For each document, output:
1. A heading with the filename (e.g., `# 01_architecture_overview.md`)
2. The full Markdown content for that file
3. Repeat for all files in order