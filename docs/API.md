# API Reference

Brenda exposes four interface surfaces:
1. **Tier 2 FastAPI Backend** (`http://127.0.0.1:18765`, `backend/main.py`)
2. **MCP Streamable HTTP Bridge** (`POST http://127.0.0.1:18765/mcp`)
3. **Tauri v2 IPC Commands** (`desktop/src-tauri/src/lib.rs`)
4. **Site Architect Express AST Server** (`http://127.0.0.1:18108` via start script, default `18102`, `apps/sovereign-studio/server/index.js`)

Interactive OpenAPI docs for the FastAPI backend are available at `http://127.0.0.1:18765/docs` when running.

---

## 1. FastAPI Backend (`127.0.0.1:18765`)

### Health & Settings
- `GET /health` — Returns `{"status": "ok", "app": "brenda", "architecture": "3-tier"}`
- `GET /api/settings` — Current `llm_base_url`, `llm_model`, and `llm_health`
- `PUT /api/settings` — Persist and reload `LocalLLMClient` settings

### Chat (`/api/chat`)
- `POST /api/chat` — Synchronous chat and `@` mention execution (`message`, `session_id`, `history`)
- `POST /api/chat/stream` — Server-Sent Events (SSE) streaming chat response

### Brain RAG (`/api/rag`)
- `GET /api/rag/docs` — List ingested documents
- `GET /api/rag/docs/{doc_id}` — Document metadata + `has_raw_pdf` flag
- `GET /api/rag/docs/{doc_id}/raw` — Inline raw PDF/file download
- `GET /api/rag/docs/{doc_id}/pages` — Rendered PNG pages of an uploaded PDF (via PyMuPDF)
- `POST /api/rag/ingest` — Ingest raw text/Markdown
- `POST /api/rag/upload` — Multipart file upload (`.pdf`, `.docx`, `.csv`, `.md`, `.txt`)
- `DELETE /api/rag/docs/{doc_id}` — Delete document from SQLite + ChromaDB
- `POST /api/rag/search` — Hybrid FTS5 + vector search with RRF and reranking

### Draft (`/api/draft` & `/api/sovereign/docs`)
- **Legacy/Core Draft (`/api/draft`)**:
  - `GET /api/draft/docs`, `POST /api/draft/docs`, `GET /api/draft/docs/{doc_id}`, `PATCH /api/draft/docs/{doc_id}`, `DELETE /api/draft/docs/{doc_id}`
- **Sovereign Docs (`/api/sovereign/docs`)**:
  - `GET ""`, `POST ""`, `GET "/{doc_id}"`, `PATCH "/{doc_id}"`, `DELETE "/{doc_id}"`
  - `POST "/{doc_id}/sync"`, `POST "/{doc_id}/sync-to-brain"`
  - `POST "/{doc_id}/export"`, `POST "/{doc_id}/export-docx"`, `POST "/{doc_id}/export-download"`, `POST "/import"`, `POST "/reveal-file"`
  - `GET "/{doc_id}/versions"`, `POST "/{doc_id}/snapshot"`, `POST "/{doc_id}/restore/{version_id}"`
  - `GET "/{doc_id}/comments"`, `POST "/{doc_id}/comments"`, `PATCH "/{doc_id}/comments/{comment_id}"`, `DELETE "/{doc_id}/comments/{comment_id}"`
  - `POST "/{doc_id}/extract-tasks"`, `POST "/{doc_id}/ai-action"`, `POST "/{doc_id}/ai-inline"`, `POST "/{doc_id}/fix-formatting"`

### Ledger & Interactive Builder (`/api/ledger`, `/api/sovereign`, `/api/builder`)
- **Core Ledger (`/api/ledger`)**:
  - `GET /api/ledger/tables`, `POST /api/ledger/tables`, `GET /api/ledger/tables/{table_id}`, `DELETE /api/ledger/tables/{table_id}`
  - `POST /api/ledger/tables/{table_id}/columns`, `POST /api/ledger/tables/{table_id}/rows`, `PATCH /api/ledger/tables/{table_id}/rows/{row_id}`, `DELETE /api/ledger/tables/{table_id}/rows/{row_id}`
  - `POST /api/ledger/tables/{table_id}/sync-brain`, `POST /api/ledger/tables/{table_id}/export-draft`
  - `POST /api/ledger/architect`, `POST /api/ledger/query` (read-only `sql_guard`)
- **Sovereign Ledger (`/api/sovereign`)**:
  - Projects: `GET /api/sovereign/projects`, `DELETE /api/sovereign/projects/{project_id}`
  - Tables/Columns/Rows: `GET|POST /api/sovereign/tables`, `PATCH|DELETE /api/sovereign/tables/{table_id}`, `GET /api/sovereign/tables/{table_id}/data`, `GET|POST /api/sovereign/tables/{table_id}/columns`, `PATCH|DELETE /api/sovereign/columns/{col_id}`, `PATCH /api/sovereign/columns/{col_id}/reorder`, `GET /api/sovereign/tables/{table_id}/column-stats`, `POST /api/sovereign/tables/{table_id}/rows`, `DELETE /api/sovereign/rows/{row_id}`, `PATCH /api/sovereign/cell`, `POST /api/sovereign/batch`
  - Analytics & Sync: `POST /api/sovereign/query`, `POST /api/sovereign/nl2sql`, `POST /api/sovereign/formula`, `POST /api/sovereign/chart`, `POST /api/sovereign/find-replace`, `POST /api/sovereign/filter`, `POST /api/sovereign/tables/{table_id}/sync-to-brain`, `POST /api/sovereign/sync-all-to-brain`
  - Import/Export: `GET /api/sovereign/tables/{table_id}/export-csv`, `GET /api/sovereign/tables/{table_id}/export-xlsx`, `POST /api/sovereign/export-pdf`, `POST /api/sovereign/tables/{table_id}/import-csv`, `POST /api/sovereign/import-csv-new`
  - Triggers: `GET /api/sovereign/tables/{table_id}/triggers`, `POST /api/sovereign/triggers`, `DELETE /api/sovereign/triggers/{trigger_id}`, `PATCH /api/sovereign/triggers/{trigger_id}/toggle`
- **Interactive Builder (`/api/builder`)**:
  - `GET /api/builder/sources`, `POST /api/builder/clarify`, `POST /api/builder/plan`, `POST /api/builder/execute`, `POST /api/builder/undo`

### DAG Engine (`/api/dag`)
- `GET /api/dag/nodes` — Node catalog
- `GET /api/dag/workflows`, `POST /api/dag/workflows` — List or save workflow definitions
- `POST /api/dag/execute` — Execute a workflow by `workflow_id` or inline `graph` (supports `run_id` and `resume_from_node`)
- `GET /api/dag/checkpoints`, `GET /api/dag/checkpoints/{run_id}` — Inspect persisted checkpoints
- `POST /api/dag/runs/{run_id}/cancel` — Cancel an active run

### Agent Security Kernel (`/api/security`)
- `POST /api/security/propose` — Validate taint & snapshot SHA-256 state hash (`403 TAINT_VIOLATION` if untrusted write)
- `POST /api/security/confirm/{confirm_id}` — Re-verify state hash and execute (`409 CONFIRM_CONFLICT` on drift)
- `POST /api/security/cancel/{confirm_id}` — Cancel pending proposal
- `GET /api/security/audit` — Query redacted tool audit logs

### Site Architect Planner (`/api`)
- `POST /api/generate-multipage-plan` — Generate multipage site architecture JSON
- `POST /api/generate-from-prompt` — Generate component tree via `PrompterLayer`
- `POST /api/restyle-component` — Restyle an existing component subtree

### Image Engine (`/v1`)
- `GET /v1/models` — List registered image models and license metadata
- `GET /v1/jobs`, `POST /v1/jobs`, `GET /v1/jobs/{job_id}` — Create and list image generation jobs
- `POST /v1/jobs/{job_id}/cancel` — Cancel a queued/running job
- `GET /v1/jobs/{job_id}/events` — SSE progress stream
- `GET /v1/assets/{filename}` — Fetch generated image asset

---

## 2. MCP Bridge (`/api/mcp/*` & `/mcp`)

- `GET /api/mcp/tools` — List tools exposed by Brenda (`rag_search`, `draft_list`, `ledger_list_tables`, `run_workflow`)
- `GET /api/mcp/servers`, `POST /api/mcp/servers`, `DELETE /api/mcp/servers/{server_id}` — Manage external MCP server configs
- `POST /mcp` — JSON-RPC 2.0 Streamable HTTP endpoint (enforces `Origin` and `Host` in `{localhost, 127.0.0.1, ::1}`)

---

## 3. Tauri v2 IPC Commands (`desktop/src-tauri/src/lib.rs`)

- `get_session_token() -> String` — Returns or generates the 256-bit session token stored in the OS data dir (`Brenda/brenda_session.token`)
- `backend_health() -> bool` — TCP check on `127.0.0.1:18765`
- `open_external_url(url: String) -> Result<(), String>` — Opens `http://` or `https://` URLs via `tauri-plugin-opener`

---

## 4. Site Architect AST Server (`127.0.0.1:18108`)

Defined in `apps/sovereign-studio/server/index.js` (if `FINCH_SESSION_TOKEN` or `backend/storage/finch_session.token` is set, requests to `/api/*` require the legacy `X-Finch-Session` header):

- **Health**: `GET /`, `GET /health`
- **Pages & Projects**: `GET /api/pages`, `POST /api/pages/create`, `POST /api/pages/delete`, `GET /api/projects`, `POST /api/projects/save`, `POST /api/projects/load`, `GET /api/export-project.zip`, `POST /api/publish-local`
- **Registry & Generation**: `GET /api/registry/components`, `POST /api/registry/generate-from-image`, `POST /api/prompter/generate`, `POST /api/prompter/generate-site`, `GET /api/workflows`
- **AST Editing & History**: `GET /api/ast/history-status`, `POST /api/ast/undo`, `POST /api/ast/redo`, `GET /api/ast/state`, `POST /api/ast/state`, `GET /api/ast/tree`, `POST /api/ast/reset`, `POST /api/ast/inject`, `POST /api/ast/inject-raw-jsx`, `POST /api/ast/inject-structured-blocks`, `POST /api/ast/inject-component`, `POST /api/ast/get-node-jsx`, `POST /api/ast/replace-node-jsx`, `POST /api/ast/reorder`, `POST /api/ast/mutate-class`, `POST /api/ast/mutate-tag`, `POST /api/ast/mutate-attr`, `POST /api/ast/mutate-text`, `POST /api/ast/bind-data`, `POST /api/ast/move-node`, `POST /api/ast/delete-node`, `POST /api/ast/duplicate-node`, `POST /api/ast/process-document`, `POST /api/upload-image`
