# Third-Party Notices

Brenda includes or relies on the following third-party software, bundled binaries, and model components. Brenda's own source code is licensed under the [MIT License](LICENSE).

## Bundled Binaries (`desktop/src-tauri/resources/`)

| Component | Source / Upstream | License | Notes |
|---|---|---|---|
| `llama-server`, `libllama`, `libggml*`, `libmtmd` | [ggerganov/llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT | Bundled in `desktop/src-tauri/resources/brenda_llm/` for local GGUF inference and embeddings |

## Rust / Tauri Desktop Shell (`desktop/src-tauri/Cargo.toml`)

Direct dependencies (and their transitive crates in `Cargo.lock`):
- `tauri` (v2) — Apache-2.0 OR MIT
- `tauri-build` (v2) — Apache-2.0 OR MIT
- `tauri-plugin-opener` (v2) — Apache-2.0 OR MIT
- `tauri-plugin-shell` (v2) — Apache-2.0 OR MIT
- `serde`, `serde_json` (v1) — Apache-2.0 OR MIT
- `dirs` (v6) — Apache-2.0 OR MIT

## Python Backend (`backend/requirements.txt` & Runtime)

Core runtime packages use permissive MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, or PSF-2.0 licenses, including:
- `fastapi`, `starlette`, `uvicorn`, `pydantic`, `httpx`, `anyio`, `psutil` (MIT / BSD-3-Clause)
- `torch`, `transformers`, `accelerate`, `diffusers`, `huggingface-hub`, `safetensors`, `sentencepiece` (BSD-3-Clause / Apache-2.0)
- `pypdf`, `pypdfium2`, `python-docx`, `pandas`, `rank-bm25`, `rapidocr-onnxruntime`, `onnxruntime` (BSD-3-Clause / Apache-2.0 / MIT)
- `ruff`, `pytest` (MIT)

Weak-copyleft / dual-licensed transitive packages present in the environment:
- `certifi` — MPL-2.0
- `tqdm` — Dual-licensed under MPL-2.0 AND MIT
- `tld` (installed in `.venv` as a transitive dependency, not imported by `backend/`) — `MPL-1.1 OR GPL-2.0-only OR LGPL-2.1-or-later`

## Node.js / Frontend Packages (`apps/`)

Across `apps/site-generator`, `apps/sovereign-studio/workspace`, and `apps/sovereign-studio/server`:
- Runtime and build dependencies (React, Vite, Express, Tailwind CSS, Lucide, etc.) are predominantly MIT, ISC, Apache-2.0, BSD-2-Clause, and BSD-3-Clause.
- Build-time CSS bundler `lightningcss` / `lightningcss-darwin-arm64` — MPL-2.0
- `ogl` — Unlicense

## Models

Default and optional model weights (downloaded on demand by the user, not bundled in the repository) are documented with their exact licenses and usage restrictions in [MODELS.md](MODELS.md) and `backend/image_service/licenses.json`:
- `Qwen2.5-1.5B-Instruct` (`brenda-operator-1.5b-4bit.gguf`), `Qwen3-4B-Instruct-2507` — Apache-2.0
- `nomic-embed-text-v1.5` — Apache-2.0
- `BAAI/bge-reranker-v2-m3` — MIT
- `black-forest-labs/FLUX.1-schnell` — Apache-2.0
- `madebyollin/sdxl-vae-fp16-fix` — MIT
- `stabilityai/stable-diffusion-xl-base-1.0` & `ByteDance/SDXL-Lightning` — CreativeML Open RAIL++-M (`OpenRAIL++`, commercial use allowed with use-based restrictions)
