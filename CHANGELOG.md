# Changelog

All notable capabilities currently present in the repository are documented below.

## [Unreleased]

### Added
- **3-Tier Workspace Architecture**: Tauri v2 desktop shell (`desktop/`), FastAPI backend (`backend/`), and SQLite/ChromaDB persistence (`backend/storage/`).
- **Brain (Hybrid RAG)**: Multi-format document ingestion (`.pdf`, `.docx`, `.csv`, `.md`, `.txt`) with parent-child chunking, FTS5 lexical search, ChromaDB vector search, RRF, and local reranking.
- **Draft (`sovereign_docs`)**: TipTap rich-text editor with version snapshots, inline comments, task extraction, AI inline actions, and Markdown/DOCX export.
- **Ledger & Interactive Builder**: Structured tables with NL-to-SQL, formulas, charts, CSV/XLSX/PDF export, triggers, and plan/execute/undo builder endpoints.
- **DAG Engine**: Acyclic workflow executor with `{{ node.<id>.<field> }}` interpolation, SQLite checkpoints, cancellation, and `human_gate` approval pauses.
- **Action Chat & MCP Bridge**: Synchronous and SSE streaming chat with `@brain`, `@draft`, `@ledger`, `@dag`, and `@image` commands, plus a localhost-guarded `/mcp` JSON-RPC endpoint.
- **Agent Security Kernel**: Write-origin taint tracking, 300s `ConfirmStore`, SHA-256 TOCTOU checks, read-only `v_*` SQL guard, and secret-redacting audit logs.
- **Image Engine (`/v1`)**: Local image generation using `FLUX.1-schnell` (`mflux`) and `SDXL-Lightning` (`diffusers`) with SQLite job tracking.
- **Site Architect (`apps/site-generator`, `apps/sovereign-studio`)**: React/Vite visual site builder, Express Babel AST compiler server, component registry, and live preview workspace.
- **Evaluation Suite (`evals/`)**: 50-sample tool-calling, taint-injection, and hallucination benchmark (`run_bench.py`).

### Changed
- Relicensed Brenda's own source code from Apache 2.0 to the MIT License (`Copyright (c) 2026 Trishansh`).
