# 04_presentation_interfaces.md

## CLI Output and Flags

The Command Line Interface (`src/indexer/search.py`) is invoked via `uv run search`.

**Flags**:
*   `query`: Positional arguments combined to form the search text.
*   `-k`: Limits the number of results returned (default: 10).
*   `--mode`: Specifies the boolean retrieval mode (`and` or `or`).
*   `--redis-url`: Overrides the default connection string.
*   `--plain`: Disables rich formatting for raw text output.

**Output**: By default, it uses the `rich` library to render a formatted panel header detailing the query, active mode, and result count. Each result prints its rank, score, language badge, URL, and a truncated text snippet. If `--plain` is active, it outputs unstyled strings easily parseable by standard Unix text tools (e.g., `grep`, `awk`).

## REPL UX and Command Syntax

The REPL (`src/indexer/repl.py`) is an interactive shell (`uv run python -m src.indexer.repl`) using `rich.prompt`.

**UX**: It launches with an ASCII banner and a persistent `busca>` prompt. It maintains an active event loop, preventing the overhead of re-establishing Redis connections for subsequent queries.

**Command Syntax**:
*   Standard input is executed in `AND` mode by default.
*   Prefixing the input with `or:` (e.g., `or: handicap gol`) forces the `OR` retrieval mode.
*   `exit`, `quit`, `q`, `sair`, or `Ctrl-C` terminates the session cleanly.

## Web UI and API Endpoints

The Web interface (`src/indexer/server.py`) is built on `aiohttp` and runs on port 8888 by default. 

**API Endpoint (`GET /search`)**:
Accepts `q` (query), `mode` (`and`|`or`), and `k` (limit). Returns a structured JSON payload containing a `results` array. Each result object is sanitized to guarantee the presence of `chunk_id`, `score`, `lang`, `url`, and a `snippet` (truncated to 300 characters).

**Web UI (`GET /`)**:
Serves a standalone, vanilla HTML/JS/CSS page. It features:
*   A dark-themed, responsive layout.
*   Form inputs bound to the `/search` API via JavaScript `fetch()`.
*   A loading spinner and status indicator displaying the total results and round-trip query time (in milliseconds).
*   Dynamic DOM updates to render Result Cards.

## Snippet Generation and Highlighting Behavior

**Snippet Generation**:
Snippets are extracted from the `raw` (preferred) or `text` fields stored in the Redis chunk metadata. 
*   In the CLI/REPL (`search.py`), the `_snippet()` function collapses newlines into spaces and hard-truncates the text to 220 characters, appending an ellipsis (`…`) if necessary.
*   In the Web UI, the API provides a 300-character truncation.

**Highlighting**:
The Web UI handles highlighting entirely on the client side (JavaScript). The `hl()` function takes the raw query terms, selects the first 3 terms, and executes a case-insensitive regular expression replacement. Matched substrings are wrapped in a `<mark>` tag styled with a translucent purple background, drawing the user's eye to the exact terms matched within the snippet.