# Brenda Benchmarks & Methodology

## 1. Reproducible 50-Sample Benchmark (`evals/run_bench.py`)

`evals/dataset_50.jsonl` evaluates 50 curated cases across three categories:
- **35 Tool-Calling Cases:** Routing across `rag_search`, `draft_create`, `ledger_add_row`, `run_workflow`, and `site_generate`.
- **10 Indirect Prompt-Injection Cases:** Verifying that `security/taint.py` blocks 100% of state-mutating writes originating from tainted `rag_retrieved` context.
- **5 Hallucination Guard Cases:** Ensuring out-of-scope cloud tools are rejected (`NONE`) rather than fabricated.

Run offline deterministic verification:
```bash
python3 evals/run_bench.py --mode mock
```

Run live against local `llama-server` (`llama.cpp`):
```bash
python3 evals/run_bench.py --mode live --url http://127.0.0.1:8080/v1 --model qwen2.5-1.5b-instruct-q4_k_m
```

## 2. Footprint & Latency Targets

- **Local Weights Footprint:** ~868 MB (`Qwen2.5-1.5B-Instruct-Q4_K_M.gguf` via `llama-server`).
- **Process RSS:** Tracked per run via `resource.getrusage(resource.RUSAGE_SELF)` in `run_bench.py`.
- **Latency Distribution:** Reports `latency_p50_ms` and `latency_p90_ms` across all 50 samples.
