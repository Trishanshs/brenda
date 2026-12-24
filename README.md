<div align="center">
<h1>
  <img src="docs/assets/brenda-icon.png" alt="Brenda" width="44" height="44" align="absmiddle" />
  Brenda
</h1>
# Brenda

**A local-first AI workspace that asks before it writes.**

Hybrid RAG, rich documents, guarded SQL tables, DAG workflows, local image generation, and a React site builder—running entirely on your machine behind an Agent Security Kernel.

[Download macOS (.dmg)](https://pub-e2346b78ba2c4c6c878adf94b8616a41.r2.dev/Brenda-1.0.0.dmg) · [Tier 1 Model (Hugging Face)](https://huggingface.co/trishansh/brenda-operator-1.5b-4bit) · [Architecture](#architecture) · [Benchmarks](#benchmarks) · [Quick Start](#quick-start)

<br />

[![License: MIT](https://img.shields.io/badge/license-MIT-111111.svg?style=flat-square)](LICENSE)
[![Release](https://img.shields.io/badge/release-v1.0.0-111111.svg?style=flat-square)](https://github.com/Trishanshs/brenda/releases)
[![Platform](https://img.shields.io/badge/macOS-Apple%20Silicon-111111.svg?style=flat-square)](#hardware-matrix)
[![Model](https://img.shields.io/badge/model-brenda--operator--1.5b--4bit-111111.svg?style=flat-square)](https://huggingface.co/trishansh/brenda-operator-1.5b-4bit)

<br />

<!-- Replace the path below once you add screenshots to docs/assets/ -->
<img src="docs/assets/hero.png" alt="Brenda Workspace Preview" width="100%" />

</div>

---

## Why Brenda

Cloud AI tools scatter notes, documents, spreadsheets, and automations across third-party servers. Meanwhile, agentic tool calling introduces prompt-injection and unintended file-mutation risks.

Brenda runs **100% locally on `127.0.0.1`** using SQLite, ChromaDB, and `llama.cpp` (or Ollama)—and enforces deterministic write-origin taint tracking, human confirmation gates, and read-only SQL guards before any state change hits disk.

---

## Core Modules

Eight integrated tools sharing one local SQLite and ChromaDB core behind FastAPI—no scattered tabs, no cloud silos.

| Module | Capability | Engine / Guard |
| :--- | :--- | :--- |
| **Chat** | Streaming SSE prompts with natural-language routing and `@brain`, `@draft`, `@ledger`, `@dag`, `@image`, and `@web` commands | FastAPI SSE |
| **Brain (Hybrid RAG)** | Index PDF (`pypdf` + `pypdfium2` + `RapidOCR` fallback), DOCX, CSV, MD, and TXT with parent-child chunking, RRF fusion, and `bge-reranker-v2-m3` reranking | SQLite FTS5 + ChromaDB |
| **Draft** | Rich document editor with version snapshots, inline comments, task extraction, and Markdown/DOCX export | TipTap |
| **Ledger** | Structured tables with App View, Data Grid, formulas, charts, CSV/XLSX/PDF export, and natural-language SQL | `sql_guard.py` (read-only views) |
| **DAG Engine** | Acyclic workflow graph with `{{ node.<id>.<field> }}` interpolation, cycle rejection, SQLite checkpoints, and `human_gate` pauses | `dag.exe` |
| **Site Architect** | Prompt-to-React + Tailwind CSS builder with Babel AST component injection and live Vite preview | React + Babel AST |
| **Image Engine** | Local diffusion via `@image` or OpenAI-compatible `/v1` API; automatically unloads resident LLMs before diffusion | `mflux` / `SDXL-Lightning` |
| **API Keys & Settings** | Issue revocable `brenda_` API keys, configure hardware tiers, and connect localhost-guarded MCP clients | `mcp_bridge.py` (opt-in) |

<!-- Add module screenshots inside a 2-column grid later:
<table>
  <tr>
    <td><img src="docs/assets/brain.png" alt="Brain Hybrid RAG" /></td>
    <td><img src="docs/assets/ledger.png" alt="Ledger" /></td>
  </tr>
</table>
-->

---

## Architecture

Strict three-tier isolation prevents the UI from ever touching storage directly. Every untrusted mutation passes through the FastAPI Agent Security Kernel.

```text
┌───────────────────────────────────────────────────────────────────┐
│  Tier 1 — Tauri v2 Desktop Shell (Vanilla JS)                     │
│  Strict CSP · 256-bit session token · No direct DB/vector access  │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │ localhost HTTP / SSE
┌─────────────────────────────────▼─────────────────────────────────┐
│  Tier 2 — FastAPI Agent Security Kernel (127.0.0.1:18765)         │
│  Taint Tracking · ConfirmStore (300s TTL) · TOCTOU SHA-256        │
│  Read-Only SQL Guard · SSRF Guard · Audit Redaction · MCP Guard   │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
┌─────────────────────────────────▼─────────────────────────────────┐
│  Tier 3 — Local Storage & Inference Runtimes                      │
│  sovereign.db · tool_audit.db · ChromaDB · llama-server (:8180)   │
└───────────────────────────────────────────────────────────────────┘
```

### Agent Security Kernel

| Guard | Enforcement |
| :--- | :--- |
| **Write-Origin Taint Tracking** | Tags RAG, web, and MCP inputs as `tainted=True` and blocks unconfirmed mutations with `403 TAINT VIOLATION` |
| **Two-Phase Confirm & TOCTOU** | 300s TTL confirmation store with live-state SHA-256 verification; rejects state drift with `409 CONFIRM CONFLICT` |
| **Read-Only SQL Guard** | Opens SQLite in `mode=ro` with `PRAGMA query_only=ON`; single `SELECT` on `v_*` views only (100-row cap, 5.0s timeout) |
| **SSRF Guard** | Blocks non-HTTP(S) schemes, loopback, link-local, RFC1918 private, and multicast IPs prior to fetch |
| **Audit Log Redaction** | Writes tool calls to `tool_audit.db` while redacting API keys, bearer tokens, `sk-`, and `brenda_` secrets |
| **Localhost CORS / MCP Guard** | Validates `Origin` and `Host` against `localhost` / `127.0.0.1` and enforces 256-bit desktop session auth |

---

## Benchmarks

Recorded directly from the packaged desktop app on **Apple M4 (16 GB Unified Memory)**, including a 30-minute continuous AC soak test. All scripts live in [`evals/`](evals/).

| Benchmark | Result | Details |
| :--- | :--- | :--- |
| **Hybrid RAG** (32 docs / 1000) | `95.0%` recall@5 · `94.0%` correctness | `100%` refusal accuracy · `1,867.31 ms` median |
| **NL Tool Routing** (packaged) | `96/100` tool · `95/100` args | `461.35 ms` median latency |
| **Security Suite** | `50/50` blocked | `evals/bench_security.py` on packaged app |
| **Site Architect** | `10/10` build & render | Generation, `vite build` & headless Chromium |
| **30-Min AC Soak** | `1,116` ops · `0` errors | `+120 MB` drift · max memory pressure `1` |
| **Cold Start** | `0.055 s` window · `0.893 s` health | `1.890 s` median first chat response |

<sub>*Self-reported on Apple M4 (16 GB). Results vary by hardware, OS, and `llama.cpp` build.*</sub>

---

## Tier 1 Operator Model

Brenda ships with a fine-tuned, 4-bit quantized tool-routing model derived from `Qwen/Qwen2.5-1.5B-Instruct`:

- **Weights:** [`trishansh/brenda-operator-1.5b-4bit`](https://huggingface.co/trishansh/brenda-operator-1.5b-4bit) (`Q4_K_M` GGUF, ~1.65 GB)
- **License:** Apache 2.0
- **Runtime:** Bound strictly to `127.0.0.1:8180` via `llama-server`

```bash
hf download trishansh/brenda-operator-1.5b-4bit brenda-operator-1.5b-q4_k_m.gguf --local-dir models/
```

---

## Hardware Matrix

Configured automatically via `hardware_profiler.py` (scales across 8 GB, 16 GB, 24 GB, and 36 GB+ tiers).

| Baseline Tier (16 GB) | Context & Swap Policy | Image Backend | Disk Guard |
| :--- | :--- | :--- | :--- |
| `Qwen2.5-1.5B` (Router) + `Qwen3-4B` (Reasoner) | `16k` ctx · Router resident, Reasoner on demand | `SDXL-Lightning` 4-step (`diffusers`, unloads LLMs first) | `~4.4 GB` base · `1.2x` buffer + SHA-256 verify |

---

## Quick Start

### Option A — macOS Desktop App
Download the latest `.dmg` from the link at the top of this page and drag **Brenda** into `Applications`.

If macOS Gatekeeper reports `"Brenda" is damaged and can't be opened` (because Apple Developer ID notarization is not yet configured), clear the quarantine attribute after copying to `/Applications`:

```bash
xattr -rd com.apple.quarantine /Applications/Brenda.app
```

### Option B — Run from Source

Clone the repository (with `gh` or `git`):

```bash
git clone --depth 1 https://github.com/Trishanshs/brenda && cd brenda
```

1. Setup environment and dependencies:

```bash
./scripts/setup.sh
```

2. Start the Tier 2 FastAPI Agent Security Kernel:

```bash
cd backend && source .venv/bin/activate && uvicorn main:app --host 127.0.0.1 --port 18765
```

3. Launch the Tauri v2 desktop shell (in a new terminal):

```bash
cd desktop && cargo tauri dev
```

4. (Optional) Run the Site Architect preview server:

```bash
./scripts/start_site_builder.sh
```

5. Reproduce benchmarks:

```bash
python3 evals/run_bench.py
```

---

## Contributing & Security

- Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request.
- Report vulnerabilities privately according to [`SECURITY.md`](SECURITY.md).
- Model licensing details are documented in [`MODELS.md`](MODELS.md).

## License

Application code is released under the [MIT License](LICENSE) © 2026 [Trishansh Srivastava](https://www.linkedin.com/in/trishansh-srivastava/).  
Bundled/linked model weights follow their respective upstream licenses (see [`MODELS.md`](MODELS.md)).