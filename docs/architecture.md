# Brenda Architecture

Brenda uses a strict **3-Tier Architecture** where the UI never accesses storage directly and all mutations pass through Tier 2 services and the Agent Security Kernel.

## 1. System Overview

```mermaid
flowchart TB
    subgraph T1["Tier 1: Presentation & Desktop Shell"]
        UI["Desktop SPA (desktop/src/)<br/>Chat | Brain | Draft | Ledger | DAG | Site Architect"]
        TAURI["Tauri v2 Rust Shell (desktop/src-tauri/)<br/>IPC + Sidecar Lifecycle + Session Token"]
        STUDIO["Site Architect Apps (apps/)<br/>Vite UI (:5176) + Express AST (:18108) + Preview (:3005)"]
    end

    subgraph T2["Tier 2: Application, Orchestration & Security (backend/)"]
        API["FastAPI Routers (main.py :18765)<br/>/api/chat, /api/rag, /api/sovereign*, /api/dag, /api/security, /mcp, /v1"]
        SEC["Agent Security Kernel (security/)<br/>Taint Tracker | ConfirmStore | TOCTOU | SQL Guard | Audit"]
        CORE["Core Services (core/, image_service/)<br/>RAG | DAGExecutor | LocalLLMClient | MCP Bridge | ImageEngine"]
    end

    subgraph T3["Tier 3: Persistence & Local Inference"]
        SQLITE["SovereignDB (backend/data/sovereign.db)<br/>SQLite + FTS5 + WAL + DAG Checkpoints"]
        CHROMA["VectorStore (backend/data/chroma/)<br/>ChromaDB Persistent"]
        AUDIT["AuditLogRepository (backend/data/tool_audit.db)"]
        JOBS["Image Jobs DB (backend/data/image_service/jobs.db)"]
        LLAMA["Local llama-server (:8180) / Embed (:8183) / Ollama"]
        IMG["Local Image Runners (mflux / diffusers)"]
    end

    UI -->|REST JSON + SSE| API
    TAURI -->|Spawns & Health-checks| API
    TAURI -->|Spawns| LLAMA
    UI -->|iframe + postMessage| STUDIO
    STUDIO -->|Planner / LLM calls| API
    API --> SEC
    API --> CORE
    SEC --> SQLITE
    SEC --> AUDIT
    CORE --> SQLITE
    CORE --> CHROMA
    CORE --> JOBS
    CORE -->|OpenAI-compatible HTTP| LLAMA
    CORE --> IMG
```

## 2. Data Flow: State-Mutating Agent Action

Untrusted context (such as retrieved RAG chunks or external MCP data) is taint-checked before any state mutation is executed. Mutations require a two-phase propose/confirm flow with SHA-256 state verification.

```mermaid
sequenceDiagram
    participant User as User / UI
    participant Chat as Tier 2 (/api/chat or /api/security)
    participant Taint as security/taint.py
    participant Store as security/confirm_store.py
    participant DB as Tier 3 (SovereignDB)

    User->>Chat: Request write action (or /api/security/propose)
    Chat->>Taint: build_taint_context(origin, retrieved_chunks)
    alt Tainted write without confirmation
        Taint-->>User: 403 TAINT_VIOLATION
    else Valid proposal
        Chat->>DB: Snapshot before_state_hash (SHA-256)
        Chat->>Store: Create pending ConfirmRecord (300s TTL)
        Store-->>User: confirm_id + diff preview
        User->>Chat: POST /api/security/confirm/{confirm_id}
        Chat->>DB: Re-hash live state inside lock
        alt State drifted
            Chat-->>User: 409 CONFIRM_CONFLICT
        else Hash matches
            Chat->>DB: Execute mutation & write redacted audit log
            Chat-->>User: 200 Executed
        end
    end
```

## 3. Key Design Decisions

- **3-Tier Isolation**: `desktop/src/app.js` communicates with `backend/main.py` solely over `http://127.0.0.1:18765` REST/SSE endpoints. Tier 2 routers delegate database operations to `backend/storage/` (`SovereignDB`, `VectorStore`, `AuditLogRepository`).
- **Write-Origin Taint & Two-Phase Confirm**: `backend/security/taint.py` tags retrieved RAG/MCP text and scans for injection directives. State-mutating writes go through `ConfirmStore` (300-second TTL) and `security/toctou.py` SHA-256 hash verification.
- **Read-Only SQL Guard**: `backend/security/sql_guard.py` opens SQLite in `mode=ro` with `PRAGMA query_only=ON`, permits only single `SELECT` queries against `v_*` views, blocks `_system_*` and `tool_audit*` tables, caps output at 100 rows, and enforces a 5.0s timeout.
- **Localhost-Only MCP & CORS**: `backend/main.py` restricts CORS to `127.0.0.1`, `localhost`, and `tauri://localhost`. `core/mcp_bridge.py` validates both `Origin` and `Host` against `{localhost, 127.0.0.1, ::1}` on `/mcp`.
- **Subprocess Sidecar Management**: `desktop/src-tauri/src/lib.rs` spawns `llama-server` (port `8180`) and `uvicorn` (port `18765`) on startup if not already listening, generates a 256-bit `BRENDA_SESSION_TOKEN`, and kills child processes on window close.
- **Standalone Site Architect**: `apps/sovereign-studio/server/index.js` uses Babel AST transforms (`ast-engine.js`) to edit React JSX files in `apps/sovereign-studio/workspace/src/`, while `apps/site-generator/` provides the visual editor UI.

## 4. DAG Execution Lifecycle

1. **Topological Sort & Cycle Check**: `DAGExecutor.topological_order()` in `backend/core/dag_executor.py` rejects cyclic graphs (`400`).
2. **Variable Interpolation**: Node parameters resolve `{{ node.<id>.<field> }}` from upstream outputs.
3. **Checkpointing**: After each node completes, state is saved to `_system_dag_checkpoints` in `sovereign.db`.
4. **Human Gate Pause/Resume**: `human_gate` nodes pause execution with `status: "awaiting_approval"` and resume deterministically from `paused_at_node`.

## 5. Folder Structure

```text
.
├── .github/workflows/ci.yml      # GitHub Actions: ruff, pytest, mock evals
├── apps/
│   ├── site-generator/           # React 19 + Vite 8 visual site builder UI (:5176)
│   └── sovereign-studio/
│       ├── projects/             # Saved site blueprints
│       ├── registry/             # Reusable JSX section templates
│       ├── server/               # Express 5 + Babel AST compiler (:18108 / :18102)
│       └── workspace/            # Live React + Vite preview target (:3005)
├── backend/
│   ├── api/                      # FastAPI routers (chat, rag, draft, ledger, sovereign, dag, mcp, security, settings, site_architect)
│   ├── core/                     # RAG service, DAG executor, LLM client, MCP bridge, Site Architect prompter
│   ├── data/                     # Gitignored runtime SQLite DBs, ChromaDB, uploads, image assets
│   ├── image_service/            # FLUX.1-schnell (mflux) & SDXL-Lightning (diffusers) job engine
│   ├── security/                 # Taint tracker, ConfirmStore, TOCTOU, SQL guard, audit redaction
│   ├── skills/site/              # Site Architect markdown design prompts
│   ├── storage/                  # SovereignDB, VectorStore, AuditLogRepository
│   └── tests/                    # Pytest unit & regression suites
├── desktop/
│   ├── src/                      # Vanilla HTML/CSS/JS SPA + TipTap bundle
│   └── src-tauri/                # Tauri v2 Rust shell + bundled llama-server resources
├── docs/                         # Architecture, Setup, Usage, API, Benchmarks
├── evals/                        # 50-sample tool-calling & taint-injection benchmark
├── models/                       # Gitignored GGUF weights (router, coder, reasoner, nomic-embed)
└── scripts/                      # setup.sh and start_site_builder.sh
```
