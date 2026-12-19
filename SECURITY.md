# Security Policy

## Architecture & Data Handling

Brenda is designed to run locally on `127.0.0.1` without sending workspace data to external cloud APIs unless explicitly configured (such as an optional `PEXELS_API_KEY` for stock image sourcing or external MCP servers).

### Agent Security Kernel (`backend/security/`)

- **Write-Origin Taint Tracking (`taint.py`)**: Context retrieved from Brain RAG (`rag_retrieved`, including `/api/rag/search`, `/api/rag/answer`, and CSV read-only SQL results), web fetches (`web_fetched`), or external MCP tools (`mcp_untrusted`) is tagged as untrusted (`tainted=True`). Unconfirmed state-mutating writes originating from tainted context or missing `X-Brenda-Origin: user_direct` are blocked (`403 TAINT_VIOLATION`); `50/50` attack cases pass in `evals/bench_security.py`.
- **Two-Phase Confirmation & TOCTOU Protection (`confirm_store.py`, `toctou.py`)**: Mutating actions proposed via `/api/security/propose` snapshot a SHA-256 `before_state_hash` with a 300-second TTL. Execution via `/api/security/confirm/{confirm_id}` re-hashes live Tier 3 state inside a lock and rejects drifted state (`409 CONFIRM_CONFLICT`).
- **Read-Only SQL Guard (`sql_guard.py`)**: Natural-language, Ledger, and Brain CSV aggregation SQL queries open SQLite in `mode=ro` with `PRAGMA query_only=ON`, allow only a single `SELECT` statement against `v_*` views, block `_system_*` and `tool_audit*` tables, cap results at 100 rows, and enforce a 5.0-second timeout.
- **Audit Log Redaction (`tool_audit.py`, `storage/audit_db.py`)**: Tool calls are recorded in an isolated SQLite database (`tool_audit.db`), with `api_key`, `token`, `Bearer ...`, `sk-...`, and `brenda_...` values redacted before persistence.

### Network & Session Controls

- **Localhost CORS & MCP Guard**: FastAPI CORS (`backend/main.py`) allows only `127.0.0.1`, `localhost`, and `tauri://localhost`. The `/mcp` endpoint (`core/mcp_bridge.py`) rejects requests whose `Origin` or `Host` is not in `{localhost, 127.0.0.1, ::1}`.
- **Session Tokens**:
  - The Tauri shell (`desktop/src-tauri/src/lib.rs`) generates a 256-bit `BRENDA_SESSION_TOKEN` stored with `0o600` permissions in the OS data directory (`Brenda/brenda_session.token`).
  - The Site Architect AST server (`apps/sovereign-studio/server/index.js`) checks the legacy `FINCH_SESSION_TOKEN` environment variable (or `backend/storage/finch_session.token`) against the `X-Finch-Session` request header when configured.

### Credential Storage

- Never commit `.env` files, `*.token` files, or API keys (`PEXELS_API_KEY`, etc.).
- Local model weights (`models/*.gguf`) and runtime databases (`backend/data/`) are excluded via [.gitignore](.gitignore).

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities. Report security issues privately via:

- **GitHub Security Advisories**: Open a private vulnerability report on the repository's **Security -> Advisories** tab.
- **Email**: `security@brenda-local.dev` (or contact the repository maintainer directly via GitHub).

Please include reproduction steps, affected file paths, and impact details. We aim to acknowledge reports within 72 hours.
