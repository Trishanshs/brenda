# Brenda Default & Optional Models (`MODELS.md`)

All default text, embedding, reranking, and OCR models in Brenda use **Apache-2.0** permissive licenses. Optional models with non-permissive or custom licenses are explicitly flagged below.

## Default Models

| Role / Tier | Model | File / Package | Quantization | Size | License | Source | Usage Restrictions |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| **Tier 1 (Router)** | `brenda-operator 1.5B (8-bit)` | `brenda-operator-1.5b-4bit.gguf` *(saved filename; downloaded from `brenda-operator-1.5b-q4_k_m.gguf`, GGUF `file_type=7`, 8-bit `Q8_0`)* | `Q8_0` | `1.65 GB` | `apache-2.0` | [trishansh/brenda-operator-1.5b-4bit](https://huggingface.co/trishansh/brenda-operator-1.5b-4bit) *(legacy repo name)* | None (Apache-2.0) |
| **Tier 1 (Router fallback)** | `Qwen2.5-1.5B-Instruct` | `qwen2.5-1.5b-instruct-q4_k_m.gguf` *(dev fallback: `models/router.gguf`)* | `Q4_K_M` | `1.12 GB` | `apache-2.0` | [Qwen/Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) | None (Apache-2.0) |
| **Tier 2 (Answerer & Reasoner, 8–16 GB)** | `Qwen3-4B-Instruct-2507` | `Qwen3-4B-Instruct-2507-Q4_K_M.gguf` | `Q4_K_M` | `2.50 GB` | `apache-2.0` | [unsloth/Qwen3-4B-Instruct-2507-GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF) | None (Apache-2.0) |
| **Tier 2 (24 GB)** | `Qwen2.5-14B-Instruct` | `Qwen2.5-14B-Instruct-Q4_K_M.gguf` | `Q4_K_M` | `9.0 GB` | `apache-2.0` | [bartowski/Qwen2.5-14B-Instruct-GGUF](https://huggingface.co/bartowski/Qwen2.5-14B-Instruct-GGUF) | None (Apache-2.0) |
| **Tier 2 (36 GB+)** | `Qwen2.5-32B-Instruct` | `Qwen2.5-32B-Instruct-Q4_K_M.gguf` | `Q4_K_M` | `19.5 GB` | `apache-2.0` | [bartowski/Qwen2.5-32B-Instruct-GGUF](https://huggingface.co/bartowski/Qwen2.5-32B-Instruct-GGUF) | None (Apache-2.0) |
| **Tier 3 (Coder, 16 GB)** | `Qwen2.5-Coder-14B-Instruct` | `Qwen2.5-Coder-14B-Instruct-Q3_K_S.gguf` | `Q3_K_S` | `8.5 GB` | `apache-2.0` | [bartowski/Qwen2.5-Coder-14B-Instruct-GGUF](https://huggingface.co/bartowski/Qwen2.5-Coder-14B-Instruct-GGUF) | None (Apache-2.0) |
| **Tier 3 (Coder, 24 GB)** | `Qwen2.5-Coder-14B-Instruct` | `Qwen2.5-Coder-14B-Instruct-Q5_K_M.gguf` | `Q5_K_M` | `10.5 GB` | `apache-2.0` | [Qwen/Qwen2.5-Coder-14B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct-GGUF) | None (Apache-2.0) |
| **Tier 3 (Coder, 36 GB+)** | `Qwen2.5-Coder-32B-Instruct` | `Qwen2.5-Coder-32B-Instruct-Q4_K_M.gguf` | `Q4_K_M` | `19.5 GB` | `apache-2.0` | [Qwen/Qwen2.5-Coder-32B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-32B-Instruct-GGUF) | None (Apache-2.0) |
| **Tier 3 (Coder dev fallback)** | `Qwen2.5-Coder-7B-Instruct` | `models/coder.gguf` *(dev fallback)* | `Q4_K_M` | `4.68 GB` | `apache-2.0` | [Qwen/Qwen2.5-Coder-7B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF) | None (Apache-2.0) |
| **Tier 4 (Embeddings)** | `nomic-embed-text-v1.5` | `nomic-embed-text-v1.5-Q4_K_M.gguf` | `Q4_K_M` | `84.1 MB` | `apache-2.0` | [nomic-ai/nomic-embed-text-v1.5-GGUF](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5-GGUF) | None (Apache-2.0) |
| **Tier 4 (Cross-Encoder Reranker, optional/dev)** | `BAAI/bge-reranker-v2-m3` | HF Transformers (`fp16` on MPS; packaged app falls back to heuristic reranker when `torch` is absent) | `FP16` | `2.27 GB` | `apache-2.0` | [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | None (Apache-2.0) |
| **Tier 5 (Document/Image OCR)** | `RapidOCR` | `rapidocr-onnxruntime` (`>=1.4.0`) | `ONNX` | `~15 MB` | `apache-2.0` | [RapidAI/RapidOCR](https://github.com/RapidAI/RapidOCR) | None (Apache-2.0); replaced `surya-ocr` (GPL-3.0 / restricted weights) |
| **Tier 6 (Image Gen, 16 GB default)** | `stabilityai/stable-diffusion-xl-base-1.0` + `ByteDance/SDXL-Lightning` (4-step) + `madebyollin/sdxl-vae-fp16-fix` *(labeled `sdxl-turbo` in hardware profile)* | Diffusers (sequential CPU offload, `local_files_only=True`) | `FP16` | `~6.9 GB` | `CreativeML Open RAIL++-M` (`MIT` for VAE) | [SDXL Base 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0), [SDXL-Lightning](https://huggingface.co/ByteDance/SDXL-Lightning) | **Flagged:** CreativeML Open RAIL++-M use-based restrictions (see official model cards) |
| **Tier 6 (Image Gen, 24 GB+)** | `black-forest-labs/FLUX.1-schnell` | Diffusers | `BF16/FP16` | `~23.8 GB` | `apache-2.0` | [black-forest-labs/FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | None (Apache-2.0) |

## Optional / Selectable Models With Usage Restrictions (Not Defaults)

| Model | License | Usage Restrictions / Notes |
| :--- | :--- | :--- |
| `DeepSeek-R1-Distill-Qwen-7B` (`models/reasoner.gguf`, `4.68 GB`) | `mit` | Permissive MIT; slower (`~16.5 s` RAG latency due to `<think>` tokens), retained as optional heavy reasoner. |
| `Llama-3.1-8B-Instruct` / `Llama-3.2-3B-Instruct` | `Llama 3.1 / 3.2 Community License` | **Flagged:** Requires attribution ("Built with Llama"), acceptable use policy, and commercial license if >700M MAU. |
| `Gemma-2-9B-Instruct` (`removed as default`) | `Gemma Terms of Use` | **Flagged:** Custom Google Gemma license with use restrictions; removed from defaults in favor of `Qwen3-4B-Instruct-2507`. |
| `stabilityai/stable-diffusion-3.5-medium` | `Stability AI Community License` | **Flagged:** Free for non-commercial and <\$1M/yr revenue; commercial license required above \$1M/yr. |
| `FLUX.1-dev` (`city96/FLUX.1-dev-gguf`) | `FLUX.1-dev Non-Commercial License` | **Flagged:** Non-commercial use only. |
