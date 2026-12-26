<div align="center"> <h1> <img src="docs/assets/brenda-icon.png" alt="Brenda" width="44" height="44" align="absmiddle" /> Brenda </h1>

Your private files stay on your Mac. So does the AI.

Search contracts, notes and tables with a local model. See the source passages, and approve chat edits before they're saved.

Download beta for Apple Silicon (.dmg) · Release v1.0.0 · Tier 1 Model (Hugging Face) · Quick Start



Show Image Release Platform


<!-- TODO: Add demo GIF showing document search with source passages and the contracts-q2.md approval prompt (e.g. docs/assets/demo.gif). -->
Read, write, query and automate on your Mac
Ask your documents — Search PDF, DOCX, CSV, Markdown and text files, with the source passages shown.
Write — Draft and edit with version history and comments.
Query your tables — Ask in plain language. These queries open SQLite in read-only mode (SELECT on v_* views, 100-row cap, 5s timeout) and cannot change data.
Workflows pause on untrusted input — Chain steps and pause for your sign-off whenever input comes from documents, the web, or connected tools. Workflows built from trusted input run without a second prompt.
Why not a cloud chat app?
	Brenda	Cloud chat apps
Where documents are processed	Your Mac (default local setup)	Provider's servers
Chat changes to your files	Wait for your approval	Depends on tool and settings
Hardest reasoning	Weaker	Usually stronger
Approval flow & security

Your own edits save right away. Chat commands that change drafts or tables, and task extraction, wait for your approval:

Untrusted content is tagged — Content from your documents, the web, or connected tools is marked untrusted (tainted=True).
You see the proposed change — Brenda shows you the proposed change before anything is written to disk.
5-minute approval window — You approve or reject it within 5 minutes.
Stale writes are refused — If the file changed in the meantime, the write is refused (SHA-256 TOCTOU check).

Limits: approval does not stop a wrong edit you approve.

Additional guards in SECURITY.md:

Blocks local network SSRF — Web fetching blocks loopback, link-local, RFC1918 private, and non-HTTP(S) addresses.
Redacts secrets in logs — Tool audit logs strip API keys, bearer tokens, sk-, and brenda_ secrets before writing to disk.
Localhost-only session checks — Desktop APIs bind to 127.0.0.1 and verify origin headers and a local 256-bit session token.
Tier 1 Operator Model

Brenda uses a fine-tuned 1.5B tool-routing model derived from Qwen/Qwen2.5-1.5B-Instruct:

Quantization & size: 8-bit (Q8_0, GGUF general.file_type = 7), 1.65 GB (1,646,573,312 bytes)
Weights: trishansh/brenda-operator-1.5b-4bit / brenda-operator-1.5b-q4_k_m.gguf (legacy repo and file names; the GGUF checkpoint itself is 8-bit Q8_0)
Embeddings: nomic-embed-text-v1.5.Q4_K_M.gguf (84.1 MB)
Total first-run model download: ~1.73 GB (1.75 GB rounded)
License: Apache 2.0 (see MODELS.md)
Runtime: Bound strictly to 127.0.0.1:8180 via llama-server
Benchmarks

Measured on a pre-release build, 16 December 2026, on Apple M4 (16 GB). Not yet rerun on v1.0.0. All scripts live in evals/.

Retrieval (32 documents, 100 questions): 97.5% recall@5 · 86.0% overall correctness · 75.0% refusal accuracy (correctly declined 15 of 20 unanswerable questions) · 812 ms median (script · raw output)
Tool routing (100 prompts): Picked the right tool in 96 of 100 prompts, with the right arguments in 95 · 461 ms median (script · raw output)
Quick Start
Option A — macOS Desktop App (v1.0.0)
Requirements: Apple Silicon (M1 or later), macOS 14+, 8 GB RAM minimum (tested on an M4 with 16 GB; 8 GB is untested).
Sizes: 170 MB .dmg download (404 MB installed app), then about 1.75 GB of first-run models.
SHA-256 (Brenda.dmg): 2f0e868057a9da78b2ee3239c349ab4c40035b6ad1535f0424852ab33559afd9
Download Brenda.dmg and verify:
bash
shasum -a 256 ~/Downloads/Brenda.dmg
Drag Brenda into Applications.
Not yet notarized by Apple: if macOS warns on first launch, open System Settings → Privacy & Security → Open Anyway (or run xattr -rd com.apple.quarantine /Applications/Brenda.app).
Option B — Run from Source

You need Python 3.11 or 3.12, Rust and the Tauri v2 CLI (cargo install tauri-cli --version "^2").

bash
git clone https://github.com/Trishanshs/brenda.git
cd brenda
./scripts/setup.sh

# Tauri expects these folders, which are not in a fresh clone
mkdir -p desktop/src-tauri/resources/models desktop/src-tauri/resources/brenda-backend
touch desktop/src-tauri/resources/models/placeholder

cd desktop && cargo tauri dev

The desktop shell starts the backend on 127.0.0.1:18765 for you.

Also in the repo

Additional modules and developer tools included in the repository:

Site Architect (apps/sovereign-studio): Prompt-to-React + Tailwind CSS builder with Babel AST component injection and live Vite preview (./scripts/start_site_builder.sh).
Local Image Engine: Local diffusion via @image or OpenAI-compatible /v1 API (SDXL-Lightning 4-step on 16 GB, FLUX.1-schnell on 24 GB+); unloads resident LLMs before diffusion.
API Keys & MCP Bridge: Issue revocable brenda_ API keys for local tools and connect localhost-guarded MCP clients (mcp_bridge.py, opt-in).
Three-tier architecture: Tauri v2 Vanilla JS shell → FastAPI Agent Security Kernel (127.0.0.1:18765) → SQLite (sovereign.db, tool_audit.db), ChromaDB, and llama-server (127.0.0.1:8180).
Additional eval suites: Security suite (evals/bench_security.py), 30-minute AC soak (evals/bench_memory_30m.py), cold start (evals/bench_cold_start.py), and Site Architect (evals/bench_site_architect.py).
Contributing & Security
Read CONTRIBUTING.md before opening a pull request.
Report vulnerabilities privately according to SECURITY.md.
Model licensing details are documented in MODELS.md.
License

Application code is released under the MIT License © 2026 Trishansh Srivastava.
Bundled/linked model weights follow their respective upstream licenses (see MODELS.md).