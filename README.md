# Brenda

A local-first AI workspace combining RAG knowledge management, document drafting, structured data tables, DAG workflows, and a React site builder behind an Agent Security Kernel.

## Why Brenda

Cloud AI tools scatter your notes, documents, spreadsheets, and automations across third-party servers, and agentic tool-calling introduces prompt-injection and unintended-mutation risks. Brenda runs locally on your machine with SQLite, ChromaDB, and `llama.cpp` (or Ollama), while enforcing write-origin taint tracking, human confirmation gates, and read-only SQL guards on every state change.

## Features

- **Brain (Hybrid RAG)** — Ingest text, Markdown, PDF (via `pypdf` + `pypdfium2` + `RapidOCR` fallback), DOCX, and CSV files into SQLite FTS5 + ChromaDB with structure-aware parent-child chunking (200-token child chunks), Reciprocal Rank Fusion (RRF), `bge-reranker-v2-m3` cross-encoder reranking, guarded read-only SQL for CSV aggregations, and cited `/api/rag/answer` responses.
- **Draft (Rich Document Editor)** — TipTap-based workspace with version snapshots, inline comments, AI actions, and Markdown/DOCX export.
- **Ledger & Interactive Builder** — Structured tables with formulas, charts, NL-to-SQL queries, CSV/XLSX/PDF export, triggers, and a plan/execute/undo builder.
- **DAG Engine** — Acyclic workflow runner with `{{ node.<id>.<field> }}` variable interpolation, SQLite checkpointing, and `human_gate` approval pauses.
- **Site Architect (Studio)** — Visual React + Tailwind CSS site builder backed by an Express Babel AST compiler and live Vite preview.
- **Action Chat** — Streaming and synchronous chat with `@brain`, `@draft`, `@ledger`, `@dag`, and `@image` commands, plus natural-language routing.
- **Image Engine** — Local diffusion generation via `mflux` (`FLUX.1-schnell`) and `diffusers` (`SDXL-Lightning`) with persistent job tracking.
- **Agent Security Kernel** — Write-origin taint tracking, SHA-256 TOCTOU state checks, 300s `ConfirmStore`, read-only SQL guard (`v_*` views only), secret-redacting audit logs, and a localhost-guarded `/mcp` JSON-RPC bridge.

## Screenshots

- `[Screenshot placeholder: Brain hybrid RAG & PDF viewer]`
- `[Screenshot placeholder: Draft TipTap editor & AI inline actions]`
- `[Screenshot placeholder: Ledger table & NL-to-SQL query view]`
- `[Screenshot placeholder: Site Architect visual builder]`

## Tech Stack

- **Desktop Shell**: Tauri v2 (Rust) + Vanilla HTML/CSS/JS SPA (TipTap, Phosphor Icons)
- **Backend**: Python (3.9+ / CI 3.11), FastAPI, Pydantic v2, Uvicorn, `httpx`, `pypdf`, `pypdfium2`, `rapidocr-onnxruntime`, `python-docx`, `transformers`, `torch`
- **Persistence**: SQLite (`sovereign.db` with FTS5 + WAL, `tool_audit.db`, `jobs.db`), ChromaDB
- **Local Inference**: OpenAI-compatible `llama-server` (`llama.cpp`, bundled macOS Metal binary) or Ollama, plus `mflux` / `diffusers` for images
- **Site Architect**: Node.js, Express 5, Babel AST (`@babel/*`), React 19, Vite 8, Tailwind CSS v4

## Quick Start

```bash
# 1. Create Python venv, install backend deps, seed SQLite, and inspect GGUF setup (untested)
./scripts/setup.sh

# 2. Start the Tier 2 FastAPI backend on http://127.0.0.1:18765 (untested)
cd backend && source .venv/bin/activate && uvicorn main:app --host 127.0.0.1 --port 18765

# 3. Optional: Run the Tauri desktop app (untested)
cd desktop/src-tauri && cargo tauri dev

# 4. Optional: Start the Site Architect services (untested)
./scripts/start_site_builder.sh
```

Verify with the offline 50-sample benchmark (tested):

```bash
python3 evals/run_bench.py --mode mock
```

See [docs/SETUP.md](docs/SETUP.md) for full prerequisites, model paths, and troubleshooting.

## Project Status

- **Working**: FastAPI backend, Agent Security Kernel (`50/50` attacks blocked on packaged app), Hybrid RAG (`95.0%` recall@5 and `94.0%` overall correctness on the 32-doc/100-question held-out set with `Qwen3-4B-Instruct-2507-Q4_K_M`), NL tool routing (`96/100` tool, `95/100` args on the 4-bit router), Site Architect (`10/10` build/render), and packaged Tauri `Brenda.app` (`30m` soak on AC power: `1,116` RAG ops, `0` errors, `phys_footprint` `+120 MB`, memory pressure `1`).
- **Environment-dependent**: Local LLM/embedding inference (requires `llama-server` + GGUF weights or Ollama) and local image generation (requires `mflux` or `diffusers`, which temporarily spikes swap/memory pressure on 16 GB machines during diffusion).
- **Experimental prototypes**: Root-level `brenda-app-shell.html`, `brenda-ui.css`, and `reui-app-shell.html` are standalone UI prototypes, not part of the packaged app.

## Limitations

- **Single-hardware test envelope**: Performance, soak, and memory-pressure measurements were collected on one Apple M4 Mac with 16 GB unified memory on AC power; behavior on 8 GB machines, Intel Macs, Linux, or Windows is not benchmarked here.
- **Synthetic evaluation corpus**: RAG, routing, and OCR accuracy numbers come from synthetic documents and test sets written by the developer rather than third-party or customer datasets.
- **Image generation memory requirements**: Tier 6 diffusion (`SDXL-Lightning` / `FLUX.1-schnell`) unloads other resident models first and refuses to start if free memory is below threshold; users on 16 GB systems should close heavy background apps before generating images.
- **Internal security testing**: The `50/50` taint/SSRF/SQL-guard results come from internal automated attack suites (`evals/bench_security.py`), not an independent external penetration test.

## Roadmap (Planned)

- Unify legacy `FINCH_SESSION_TOKEN` / `X-Finch-Session` naming in `apps/` to `BRENDA_*`.
- Bundle automated desktop and Site Architect checks into CI alongside backend tests.

## Documentation

- [Models & Licenses](MODELS.md) — Default and optional models, licenses, sizes, and usage restrictions
- [Architecture](docs/architecture.md) — 3-tier design, data flows, security kernel, and folder layout
- [Setup Guide](docs/SETUP.md) — Prerequisites, installation, environment variables, and building
- [Usage Guide](docs/USAGE.md) — Core workflows for Brain, Draft, Ledger, DAG Engine, Site Architect, and Chat
- [API Reference](docs/API.md) — FastAPI endpoints, MCP bridge, Tauri IPC, and AST server routes
- [Benchmarks](docs/benchmarks.md) — 50-sample eval methodology and latency/RSS targets
- [Contributing](CONTRIBUTING.md) — Development workflow, linting, and pull requests
- [Security](SECURITY.md) — Threat model, key/token handling, and vulnerability reporting
- [Changelog](CHANGELOG.md) — Unreleased summary of current capabilities

## License

Brenda's own source code is licensed under the [MIT License](LICENSE) (`Copyright (c) 2026 Trishansh`). All default models, embeddings, rerankers, and OCR dependencies use permissive **Apache-2.0** or **BSD/MIT** licenses; see [MODELS.md](MODELS.md) for optional models with usage restrictions (such as Tier 6 image generation).
