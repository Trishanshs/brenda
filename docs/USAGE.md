# Usage Guide

Brenda organizes work into six desktop tabs plus an Action Chat drawer.

## 1. Action Chat (`@` Mentions & Streaming)

Open **Chat** from the sidebar or header (`AI Assistant`). You can send plain prompts to the local LLM or prefix messages with `@` commands:

- `@brain <query>` — Runs hybrid FTS5 + ChromaDB search against ingested documents.
- `@draft create <title> | <content>` — Proposes creating a Draft (requires confirmation).
- `@draft append <doc> | <content>` — Proposes appending to an existing Draft.
- `@ledger tables` — Lists available Ledger tables and views.
- `@ledger add <table> Key=Val` — Proposes adding a row to a Ledger table.
- `@ledger SELECT ... FROM v_<table>` — Runs a read-only SQL query guarded by `sql_guard.py`.
- `@dag run <workflow_id>` — Executes a saved DAG workflow.
- `@image <prompt>` — Routes to the local Image Engine (`FLUX.1-schnell` / `SDXL-Lightning`).

Example API call (untested):

```bash
curl -X POST http://127.0.0.1:18765/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "@brain Brenda", "session_id": "default"}'
```

## 2. Brain (Hybrid RAG Knowledge Base)

1. Open the **Brain** tab.
2. Upload `.pdf`, `.docx`, `.csv`, `.md`, or `.txt` files (`POST /api/rag/upload`), or paste text directly (`POST /api/rag/ingest`). Image-only PDF pages automatically fall back to `RapidOCR` (`rapidocr-onnxruntime`, Apache-2.0).
3. Search using hybrid lexical (FTS5) + semantic vector (ChromaDB) retrieval with RRF and `bge-reranker-v2-m3` (`POST /api/rag/search`). CSV totals, counts, and filtered aggregations route to guarded read-only SQL (`v_csv_*` views).
4. Generate cited answers with weak-evidence refusal via `POST /api/rag/answer` (defaults to `tier2`, `Qwen3-4B-Instruct-2507-Q4_K_M`).
5. For uploaded PDFs, open the document viewer to inspect rendered pages (`GET /api/rag/docs/{doc_id}/pages`, rendered via `pypdfium2`) or the raw file (`GET /api/rag/docs/{doc_id}/raw`).

## 3. Draft (Document Editor)

1. Open **Draft** to create or edit rich documents backed by TipTap (`tiptap-bundle.js`) and `/api/sovereign/docs`.
2. Create version snapshots (`POST /api/sovereign/docs/{doc_id}/snapshot`) and restore previous versions (`POST /api/sovereign/docs/{doc_id}/restore/{version_id}`).
3. Add inline comments, extract tasks (`POST /api/sovereign/docs/{doc_id}/extract-tasks`), or run inline AI edits (`POST /api/sovereign/docs/{doc_id}/ai-inline`).
4. Export to Markdown or `.docx` (`POST /api/sovereign/docs/{doc_id}/export-docx`), or sync a draft into Brain (`POST /api/sovereign/docs/{doc_id}/sync-to-brain`).

## 4. Ledger & Interactive Builder

1. Open **Ledger** to manage structured tables (`/api/sovereign/tables` and `/api/ledger/tables`).
2. Import CSVs (`POST /api/sovereign/import-csv-new`), run formulas (`POST /api/sovereign/formula`), or generate charts (`POST /api/sovereign/chart`).
3. Query tables with natural language (`POST /api/sovereign/nl2sql`) or guarded read-only SQL (`POST /api/ledger/query`).
4. Export tables as CSV, XLSX, or PDF, or sync rows to Brain (`POST /api/sovereign/tables/{table_id}/sync-to-brain`).
5. Use the **Interactive Builder** (`/api/builder/clarify`, `/api/builder/plan`, `/api/builder/execute`, `/api/builder/undo`) to plan and apply multi-step data operations.

## 5. DAG Engine (Workflows)

1. Open **DAG Engine** to inspect available node types (`GET /api/dag/nodes`).
2. Save a workflow graph (`POST /api/dag/workflows`) with edges and `{{ node.<id>.<field> }}` parameter references.
3. Execute (`POST /api/dag/execute`). Each node is checkpointed to SQLite.
4. If the graph includes a `human_gate` node, execution pauses with `status: "awaiting_approval"` and can be resumed from `paused_at_node`.

## 6. Site Architect (Studio)

1. Start the Site Architect services (`./scripts/start_site_builder.sh`), then open the **Site Architect** tab (or visit `http://localhost:5176/`).
2. Generate a multipage plan or page from a prompt via `/api/generate-multipage-plan` or `/api/generate-from-prompt`, or inject components from `apps/sovereign-studio/registry/` using the AST server (`:18108`).
3. Preview live changes at `http://localhost:3005/`, save projects to `apps/sovereign-studio/projects/`, or export a `.zip` (`GET /api/export-project.zip`).

## 7. Security Confirmation Flow

State-mutating agent writes proposed through `/api/security/propose` return a `confirm_id`, `diff_before`, `diff_after`, and `before_state_hash` (valid for 300 seconds):

- Confirm: `POST /api/security/confirm/{confirm_id}`
- Cancel: `POST /api/security/cancel/{confirm_id}`
- Inspect redacted audit trail: `GET /api/security/audit`
