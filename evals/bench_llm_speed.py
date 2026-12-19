#!/usr/bin/env python3
"""Test 2: LLM speed benchmark for router (8180) and reasoner (8181).
20 runs each for short, medium, and long prompts (~300-400 output tokens).
"""
from __future__ import annotations

import json
import math
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx

OUT_PATH = Path("evals/results_20261215/raw/llm_speed.json")

TOPICS = [
    "SQLite WAL concurrency and checkpointing",
    "HTTP/2 multiplexing and head-of-line blocking",
    "LSM-tree compaction strategies in key-value stores",
    "CPU cache coherence protocols like MESI",
    "TLS 1.3 handshake and 0-RTT resumption",
    "B-tree vs B+tree indexing in relational databases",
    "Consistent hashing and virtual nodes in distributed caches",
    "Raft consensus leader election and log replication",
    "macOS unified memory architecture and Metal GPU buffers",
    "Vector quantization and HNSW graph search",
    "OAuth 2.0 PKCE flow and token rotation",
    "Zero-copy I/O with sendfile and mmap",
    "Garbage collection generational vs tracing collectors",
    "Backpressure and flow control in async streams",
    "Content-addressable storage and Merkle DAGs",
    "CRDTs for conflict-free offline replication",
    "DNSSEC chain of trust and key rollover",
    "eBPF packet filtering and kernel tracing",
    "MVCC snapshot isolation and write skew",
    "Transformer KV-cache memory layout and paged attention",
]

MEDIUM_FILLER = (
    "System telemetry over the past quarter indicates that local-first desktop workloads "
    "spend 38% of wall time in I/O serialization, 27% in embedding and index lookups, "
    "and 35% in autoregressive token generation. Memory pressure spikes occur primarily "
    "when large context windows coincide with background document ingestion, causing "
    "compressed memory pages to spill to swap. Engineering teams have evaluated batching "
    "policies, chunk-size tuning, hybrid BM25+dense retrieval fusion, and strict token "
    "budgeting to keep p95 latency predictable under concurrent local requests. "
    "Furthermore, audit logs show that unindexed metadata scans degrade linearly once "
    "workspace document counts exceed ten thousand entries, whereas pre-computed "
    "materialized views and bounded FTS5 queries maintain sub-20ms retrieval times. "
) * 3  # ~360-450 tokens

LONG_FILLER = (MEDIUM_FILLER + "\n") * 4  # ~1500-1800 tokens


def build_prompt(length_tier: str, idx: int) -> str:
    topic = TOPICS[idx % len(TOPICS)]
    instruction = (
        f"Write a thorough, detailed 450-word technical explanation of {topic}, "
        "covering core mechanics, performance trade-offs, memory behavior, and failure modes. "
        "Use complete paragraphs and do not stop early."
    )
    if length_tier == "short":
        return instruction
    if length_tier == "medium":
        return f"Context:\n{MEDIUM_FILLER}\n\nTask:\n{instruction}"
    return f"Extended Context:\n{LONG_FILLER}\n\nTask:\n{instruction}"


def percentile(values: List[float], pct: float) -> float:
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f, c = math.floor(k), math.ceil(k)
    if f == c:
        return round(s[int(k)], 3)
    return round(s[f] * (c - k) + s[c] * (k - f), 3)


def stats(values: List[float]) -> Dict[str, Any]:
    if not values:
        return {"n": 0}
    out: Dict[str, Any] = {
        "n": len(values),
        "median": round(statistics.median(values), 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }
    if len(values) >= 20:
        out["p95"] = percentile(values, 95)
    return out


def run_single(client: httpx.Client, url: str, model: str, prompt: str, max_tokens: int = 400) -> Dict[str, Any]:
    t0 = time.monotonic()
    ttft_ms = None
    chunks: List[str] = []
    timings: Dict[str, Any] = {}
    usage: Dict[str, Any] = {}
    error = None

    try:
        with client.stream(
            "POST",
            f"{url}/v1/chat/completions",
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": max_tokens,
                "stream": True,
                "stream_options": {"include_usage": True},
            },
            timeout=180.0,
        ) as resp:
            if resp.status_code != 200:
                error = f"HTTP {resp.status_code}: {resp.read().decode(errors='replace')[:200]}"
            else:
                for line in resp.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    obj = json.loads(data_str)
                    if "usage" in obj and obj["usage"]:
                        usage = obj["usage"]
                    if "timings" in obj and obj["timings"]:
                        timings = obj["timings"]
                    choices = obj.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        text = delta.get("content") or delta.get("reasoning_content") or ""
                        if text:
                            if ttft_ms is None:
                                ttft_ms = round((time.monotonic() - t0) * 1000.0, 2)
                            chunks.append(text)
    except Exception as exc:
        error = str(exc)

    wall_s = round(time.monotonic() - t0, 3)
    output_text = "".join(chunks)
    prompt_tokens = usage.get("prompt_tokens") or timings.get("prompt_n") or 0
    completion_tokens = usage.get("completion_tokens") or timings.get("predicted_n") or 0
    prompt_tps = timings.get("prompt_per_second")
    gen_tps = timings.get("predicted_per_second")

    if prompt_tps is None and prompt_tokens and ttft_ms:
        prompt_tps = round(prompt_tokens / (ttft_ms / 1000.0), 2)
    if gen_tps is None and completion_tokens and wall_s and ttft_ms is not None:
        gen_time = max(0.001, wall_s - (ttft_ms / 1000.0))
        gen_tps = round(completion_tokens / gen_time, 2)

    return {
        "ttft_ms": ttft_ms,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "prompt_tps": round(prompt_tps, 2) if prompt_tps is not None else None,
        "gen_tps": round(gen_tps, 2) if gen_tps is not None else None,
        "wall_s": wall_s,
        "output_text": output_text,
        "error": error,
    }


def main() -> None:
    targets = [
        ("router", "http://127.0.0.1:8180", "router.gguf"),
        ("reasoner", "http://127.0.0.1:8181", "reasoner.gguf"),
    ]
    lengths = ["short", "medium", "long"]
    results: Dict[str, Any] = {"runs": {}, "summary": {}}

    client = httpx.Client(trust_env=False)
    try:
        for role, url, model in targets:
            results["runs"][role] = {}
            results["summary"][role] = {}
            for length in lengths:
                tier_runs = []
                for i in range(20):
                    prompt = build_prompt(length, i)
                    r = run_single(client, url, model, prompt, max_tokens=400)
                    r["run"] = i + 1
                    r["prompt"] = prompt
                    tier_runs.append(r)
                    print(
                        f"[{role}][{length}][{i+1}/20] ttft={r['ttft_ms']}ms "
                        f"ptok={r['prompt_tokens']} ({r['prompt_tps']} t/s) "
                        f"ctok={r['completion_tokens']} ({r['gen_tps']} t/s) err={r['error']}",
                        flush=True,
                    )
                results["runs"][role][length] = tier_runs
                ok = [x for x in tier_runs if x["error"] is None]
                results["summary"][role][length] = {
                    "samples": len(tier_runs),
                    "failures": len(tier_runs) - len(ok),
                    "ttft_ms": stats([x["ttft_ms"] for x in ok if x["ttft_ms"] is not None]),
                    "prompt_tps": stats([x["prompt_tps"] for x in ok if x["prompt_tps"] is not None]),
                    "gen_tps": stats([x["gen_tps"] for x in ok if x["gen_tps"] is not None]),
                    "completion_tokens": stats([float(x["completion_tokens"]) for x in ok]),
                }
    finally:
        client.close()

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(results, indent=2))
    print("SUMMARY:", json.dumps(results["summary"], indent=2))


if __name__ == "__main__":
    main()
